from flask import Flask, request, jsonify, make_response, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from functools import wraps
import os
import csv
import io
import re
import sendgrid
from sendgrid.helpers.mail import Mail, To

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'aviagreene-dev-secret-change-in-prod')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///aviagreene.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['ADMIN_USERNAME'] = os.environ.get('ADMIN_USERNAME', 'admin')
app.config['ADMIN_PASSWORD'] = os.environ.get('ADMIN_PASSWORD', 'aviagreene2026')
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=2)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'None'
app.config['SESSION_COOKIE_SECURE'] = True
app.config['SENDGRID_API_KEY'] = os.environ.get('SENDGRID_API_KEY', '')
app.config['SENDGRID_FROM_EMAIL'] = os.environ.get('SENDGRID_FROM_EMAIL', 'ops@aviagreene.com')
app.config['ADMIN_EMAIL'] = os.environ.get('ADMIN_EMAIL', 'ops@aviagreene.com')

# CORS — must be set to your Hostinger domain
ALLOWED_ORIGINS = os.environ.get(
    'ALLOWED_ORIGINS',
    'https://www.aviagreene.com,https://aviagreene.com,http://localhost:5500'
).split(',')

db = SQLAlchemy(app)


# ─── CORS helper ──────────────────────────────────────────────────────────────

def add_cors_headers(response, origin=None):
    if origin and origin in ALLOWED_ORIGINS:
        response.headers['Access-Control-Allow-Origin'] = origin
    else:
        response.headers['Access-Control-Allow-Origin'] = ALLOWED_ORIGINS[0]
    response.headers['Access-Control-Allow-Credentials'] = 'true'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type, X-Requested-With'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    return response


@app.after_request
def cors_after_request(response):
    origin = request.headers.get('Origin', '')
    return add_cors_headers(response, origin)


@app.route('/', defaults={'path': ''}, methods=['OPTIONS'])
@app.route('/<path:path>', methods=['OPTIONS'])
def options_handler(path):
    response = make_response('', 204)
    return response


# ─── Email helper ─────────────────────────────────────────────────────────────

def send_email(to, subject, html_content):
    api_key = app.config.get('SENDGRID_API_KEY', '')
    from_email = app.config.get('SENDGRID_FROM_EMAIL', 'ops@aviagreene.com')
    if not api_key:
        return
    try:
        sg = sendgrid.SendGridAPIClient(api_key=api_key)
        message = Mail(from_email=from_email, to_emails=To(to),
                       subject=subject, html_content=html_content)
        sg.send(message)
    except Exception as e:
        app.logger.error(f'SendGrid error: {e}')


# ─── Models ───────────────────────────────────────────────────────────────────

class QuoteRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_type = db.Column(db.String(20), default='individual')
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(40))
    company_name = db.Column(db.String(120))
    job_title = db.Column(db.String(80))
    country = db.Column(db.String(80))
    operator_name = db.Column(db.String(120))
    aircraft_type = db.Column(db.String(120))
    fleet_size = db.Column(db.String(20))
    base_airport = db.Column(db.String(20))
    service = db.Column(db.String(80))
    requirements = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='new')

    def to_dict(self):
        return {
            'id': self.id,
            'client_type': self.client_type,
            'full_name': self.full_name,
            'email': self.email,
            'phone': self.phone,
            'company_name': self.company_name,
            'job_title': self.job_title,
            'country': self.country,
            'operator_name': self.operator_name,
            'aircraft_type': self.aircraft_type,
            'fleet_size': self.fleet_size,
            'base_airport': self.base_airport,
            'service': self.service,
            'requirements': self.requirements,
            'created_at': self.created_at.isoformat(),
            'status': self.status,
        }


class BlogPost(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False)
    excerpt = db.Column(db.Text)
    content = db.Column(db.Text)
    category = db.Column(db.String(60))
    published_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_published = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'slug': self.slug,
            'excerpt': self.excerpt,
            'content': self.content,
            'category': self.category,
            'published_at': self.published_at.isoformat(),
            'is_published': self.is_published,
        }


class ActivityLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {'id': self.id, 'action': self.action, 'created_at': self.created_at.isoformat()}


class Testimonial(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    title = db.Column(db.String(120))
    body = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'title': self.title,
            'body': self.body,
            'status': self.status,
            'created_at': self.created_at.isoformat(),
        }


# ─── Helpers ──────────────────────────────────────────────────────────────────

def log_activity(action):
    try:
        entry = ActivityLog(action=action)
        db.session.add(entry)
        db.session.commit()
    except Exception as e:
        app.logger.error(f'Activity log error: {e}')


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


# ─── Public API routes ────────────────────────────────────────────────────────

@app.route('/api/testimonials', methods=['GET'])
def api_testimonials():
    testimonials = Testimonial.query.filter_by(status='approved').order_by(
        Testimonial.created_at.desc()).all()
    return jsonify([t.to_dict() for t in testimonials])


@app.route('/api/testimonials/submit', methods=['POST'])
def api_testimonial_submit():
    data = request.get_json()
    name = (data.get('name') or '').strip()
    title = (data.get('title') or '').strip()
    body = (data.get('body') or '').strip()
    if not name or not body:
        return jsonify({'error': 'Name and testimonial are required.'}), 400
    t = Testimonial(name=name, title=title, body=body, status='pending')
    db.session.add(t)
    db.session.commit()
    log_activity(f'New testimonial submitted by {name}')
    return jsonify({'message': 'Testimonial submitted for review. Thank you!'})


@app.route('/api/blog', methods=['GET'])
def api_blog():
    posts = BlogPost.query.filter_by(is_published=True).order_by(
        BlogPost.published_at.desc()).all()
    return jsonify([p.to_dict() for p in posts])


@app.route('/api/blog/<slug>', methods=['GET'])
def api_blog_post(slug):
    post = BlogPost.query.filter_by(slug=slug, is_published=True).first()
    if not post:
        return jsonify({'error': 'Post not found'}), 404
    return jsonify(post.to_dict())


@app.route('/api/quote', methods=['POST'])
def api_quote():
    data = request.get_json()

    required = ['full_name', 'email', 'service']
    missing = [f for f in required if not (data.get(f) or '').strip()]
    if missing:
        return jsonify({'error': f'Missing required fields: {", ".join(missing)}'}), 400

    email = data.get('email', '').strip()
    if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email):
        return jsonify({'error': 'Invalid email address.'}), 400

    q = QuoteRequest(
        client_type=data.get('client_type', 'individual'),
        full_name=data.get('full_name', '').strip(),
        email=email,
        phone=(data.get('phone') or '').strip(),
        company_name=(data.get('company_name') or '').strip(),
        job_title=(data.get('job_title') or '').strip(),
        country=(data.get('country') or '').strip(),
        operator_name=(data.get('operator_name') or '').strip(),
        aircraft_type=(data.get('aircraft_type') or '').strip(),
        fleet_size=(data.get('fleet_size') or '').strip(),
        base_airport=(data.get('base_airport') or '').strip(),
        service=data.get('service', '').strip(),
        requirements=(data.get('requirements') or '').strip(),
    )
    db.session.add(q)
    db.session.commit()
    log_activity(f'New quote request from {q.full_name} ({q.email}) for {q.service}')

    # Send emails
    try:
        from flask import render_template
        admin_html = f"""
        <h2>New Quote Request</h2>
        <p><b>Name:</b> {q.full_name}</p>
        <p><b>Email:</b> {q.email}</p>
        <p><b>Phone:</b> {q.phone}</p>
        <p><b>Service:</b> {q.service}</p>
        <p><b>Requirements:</b> {q.requirements}</p>
        <p><b>Submitted:</b> {q.created_at.strftime('%d %b %Y %H:%M UTC')}</p>
        """
        send_email(app.config['ADMIN_EMAIL'], f'New Quote Request – {q.service}', admin_html)

        client_html = f"""
        <h2>Thank you, {q.full_name}</h2>
        <p>We have received your quote request for <b>{q.service}</b> and will be in touch within 24 hours.</p>
        <p>– AviaGreene Operations</p>
        """
        send_email(q.email, 'Your AviaGreene Quote Request', client_html)
    except Exception as e:
        app.logger.error(f'Email error: {e}')

    return jsonify({'message': 'Your request has been submitted. We will be in touch within 24 hours.'})


@app.route('/api/contact', methods=['POST'])
def api_contact():
    """Same as quote but for the general contact form."""
    return api_quote()


# ─── Admin Auth API ───────────────────────────────────────────────────────────

@app.route('/api/admin/login', methods=['POST'])
def api_admin_login():
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    if (username == app.config['ADMIN_USERNAME'] and
            password == app.config['ADMIN_PASSWORD']):
        session.permanent = True
        session['admin_logged_in'] = True
        log_activity(f'Admin login: {username}')
        return jsonify({'message': 'Logged in'})
    return jsonify({'error': 'Invalid credentials'}), 401


@app.route('/api/admin/logout', methods=['POST'])
@login_required
def api_admin_logout():
    session.clear()
    return jsonify({'message': 'Logged out'})


@app.route('/api/admin/check', methods=['GET'])
def api_admin_check():
    return jsonify({'logged_in': bool(session.get('admin_logged_in'))})


# ─── Admin Data API ───────────────────────────────────────────────────────────

@app.route('/api/admin/dashboard', methods=['GET'])
@login_required
def api_admin_dashboard():
    total = QuoteRequest.query.count()
    new = QuoteRequest.query.filter_by(status='new').count()
    in_progress = QuoteRequest.query.filter_by(status='in_progress').count()
    resolved = QuoteRequest.query.filter_by(status='resolved').count()
    recent = QuoteRequest.query.order_by(QuoteRequest.created_at.desc()).limit(5).all()
    pending_t = Testimonial.query.filter_by(status='pending').count()
    return jsonify({
        'total_quotes': total,
        'new_quotes': new,
        'in_progress_quotes': in_progress,
        'resolved_quotes': resolved,
        'recent_quotes': [q.to_dict() for q in recent],
        'pending_testimonials': pending_t,
    })


@app.route('/api/admin/quotes', methods=['GET'])
@login_required
def api_admin_quotes():
    status_filter = request.args.get('status', '')
    service_filter = request.args.get('service', '')
    query = QuoteRequest.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    if service_filter:
        query = query.filter_by(service=service_filter)
    quotes = query.order_by(QuoteRequest.created_at.desc()).all()
    services = db.session.query(QuoteRequest.service).distinct().all()
    return jsonify({
        'quotes': [q.to_dict() for q in quotes],
        'services': [s[0] for s in services],
    })


@app.route('/api/admin/quotes/<int:quote_id>', methods=['GET'])
@login_required
def api_admin_quote_detail(quote_id):
    q = QuoteRequest.query.get_or_404(quote_id)
    return jsonify(q.to_dict())


@app.route('/api/admin/quotes/<int:quote_id>/status', methods=['POST'])
@login_required
def api_admin_quote_status(quote_id):
    q = QuoteRequest.query.get_or_404(quote_id)
    data = request.get_json()
    new_status = data.get('status')
    if new_status not in ('new', 'in_progress', 'resolved'):
        return jsonify({'error': 'Invalid status'}), 400
    q.status = new_status
    db.session.commit()
    log_activity(f'Quote #{quote_id} status changed to {new_status}')
    return jsonify({'message': 'Status updated'})


@app.route('/api/admin/quotes/<int:quote_id>/delete', methods=['POST'])
@login_required
def api_admin_quote_delete(quote_id):
    q = QuoteRequest.query.get_or_404(quote_id)
    db.session.delete(q)
    db.session.commit()
    log_activity(f'Quote #{quote_id} deleted')
    return jsonify({'message': 'Deleted'})


@app.route('/api/admin/quotes/export', methods=['GET'])
@login_required
def api_admin_quotes_export():
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    service_filter = request.args.get('service', '')
    status_filter = request.args.get('status', '')

    query = QuoteRequest.query
    if date_from:
        try:
            query = query.filter(QuoteRequest.created_at >= datetime.strptime(date_from, '%Y-%m-%d'))
        except ValueError:
            pass
    if date_to:
        try:
            query = query.filter(QuoteRequest.created_at <= datetime.strptime(date_to, '%Y-%m-%d') + timedelta(days=1))
        except ValueError:
            pass
    if service_filter:
        query = query.filter_by(service=service_filter)
    if status_filter:
        query = query.filter_by(status=status_filter)

    quotes = query.order_by(QuoteRequest.created_at.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'Date', 'Name', 'Email', 'Phone', 'Client Type',
                     'Company', 'Job Title', 'Country', 'Service',
                     'Operator', 'Aircraft', 'Fleet Size', 'Base Airport',
                     'Requirements', 'Status'])
    for q in quotes:
        writer.writerow([
            q.id, q.created_at.strftime('%Y-%m-%d %H:%M'),
            q.full_name, q.email, q.phone or '', q.client_type,
            q.company_name or '', q.job_title or '', q.country or '',
            q.service, q.operator_name or '', q.aircraft_type or '',
            q.fleet_size or '', q.base_airport or '',
            (q.requirements or '').replace('\n', ' '), q.status,
        ])

    response = make_response(output.getvalue())
    response.headers['Content-Type'] = 'text/csv'
    response.headers['Content-Disposition'] = 'attachment; filename=quotes_export.csv'
    return response


@app.route('/api/admin/blog', methods=['GET'])
@login_required
def api_admin_blog():
    posts = BlogPost.query.order_by(BlogPost.published_at.desc()).all()
    return jsonify([p.to_dict() for p in posts])


@app.route('/api/admin/blog', methods=['POST'])
@login_required
def api_admin_blog_new():
    data = request.get_json()
    title = (data.get('title') or '').strip()
    content = (data.get('content') or '').strip()
    if not title or not content:
        return jsonify({'error': 'Title and content are required.'}), 400

    slug = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')
    base_slug = slug
    counter = 1
    while BlogPost.query.filter_by(slug=slug).first():
        slug = f'{base_slug}-{counter}'
        counter += 1

    post = BlogPost(
        title=title,
        slug=slug,
        excerpt=(data.get('excerpt') or '').strip(),
        content=content,
        category=(data.get('category') or '').strip(),
        is_published=bool(data.get('is_published', True)),
    )
    db.session.add(post)
    db.session.commit()
    log_activity(f'Blog post created: {title}')
    return jsonify(post.to_dict())


@app.route('/api/admin/blog/<int:post_id>', methods=['PUT'])
@login_required
def api_admin_blog_edit(post_id):
    post = BlogPost.query.get_or_404(post_id)
    data = request.get_json()
    post.title = (data.get('title') or post.title).strip()
    post.excerpt = (data.get('excerpt') or '').strip()
    post.content = (data.get('content') or post.content).strip()
    post.category = (data.get('category') or '').strip()
    post.is_published = bool(data.get('is_published', post.is_published))
    db.session.commit()
    log_activity(f'Blog post updated: {post.title}')
    return jsonify(post.to_dict())


@app.route('/api/admin/blog/<int:post_id>', methods=['DELETE'])
@login_required
def api_admin_blog_delete(post_id):
    post = BlogPost.query.get_or_404(post_id)
    log_activity(f'Blog post deleted: {post.title}')
    db.session.delete(post)
    db.session.commit()
    return jsonify({'message': 'Deleted'})


@app.route('/api/admin/testimonials', methods=['GET'])
@login_required
def api_admin_testimonials():
    testimonials = Testimonial.query.order_by(Testimonial.created_at.desc()).all()
    return jsonify([t.to_dict() for t in testimonials])


@app.route('/api/admin/testimonials/<int:t_id>/approve', methods=['POST'])
@login_required
def api_admin_testimonial_approve(t_id):
    t = Testimonial.query.get_or_404(t_id)
    t.status = 'approved'
    db.session.commit()
    log_activity(f'Testimonial approved: {t.name}')
    return jsonify({'message': 'Approved'})


@app.route('/api/admin/testimonials/<int:t_id>/unapprove', methods=['POST'])
@login_required
def api_admin_testimonial_unapprove(t_id):
    t = Testimonial.query.get_or_404(t_id)
    t.status = 'pending'
    db.session.commit()
    return jsonify({'message': 'Unapproved'})


@app.route('/api/admin/testimonials/<int:t_id>/delete', methods=['POST'])
@login_required
def api_admin_testimonial_delete(t_id):
    t = Testimonial.query.get_or_404(t_id)
    log_activity(f'Testimonial deleted: {t.name}')
    db.session.delete(t)
    db.session.commit()
    return jsonify({'message': 'Deleted'})


@app.route('/api/admin/activity', methods=['GET'])
@login_required
def api_admin_activity():
    logs = ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(100).all()
    return jsonify([l.to_dict() for l in logs])


# ─── Sitemap & robots (keep server-side for SEO) ─────────────────────────────

@app.route('/sitemap.xml')
def sitemap():
    base = 'https://www.aviagreene.com'
    today = datetime.utcnow().strftime('%Y-%m-%d')
    static_urls = [
        ('/', '1.0', 'weekly'), ('/about', '0.8', 'monthly'),
        ('/services', '0.9', 'weekly'), ('/services/ground-handling', '0.8', 'monthly'),
        ('/services/global-fuel', '0.8', 'monthly'), ('/services/overflight-permits', '0.8', 'monthly'),
        ('/services/flight-dispatch', '0.8', 'monthly'), ('/services/catering', '0.8', 'monthly'),
        ('/services/hotac', '0.8', 'monthly'), ('/services/ground-transportation', '0.8', 'monthly'),
        ('/services/pilgrimage', '0.8', 'monthly'), ('/global-reach', '0.7', 'monthly'),
        ('/blog', '0.7', 'weekly'), ('/contact', '0.8', 'monthly'),
        ('/faq', '0.7', 'monthly'), ('/testimonials', '0.6', 'monthly'),
    ]
    xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path, priority, freq in static_urls:
        xml.append(f'  <url><loc>{base}{path}</loc><lastmod>{today}</lastmod><changefreq>{freq}</changefreq><priority>{priority}</priority></url>')
    for post in BlogPost.query.filter_by(is_published=True).all():
        xml.append(f'  <url><loc>{base}/blog/{post.slug}</loc><lastmod>{post.published_at.strftime("%Y-%m-%d")}</lastmod><changefreq>monthly</changefreq><priority>0.6</priority></url>')
    xml.append('</urlset>')
    response = make_response('\n'.join(xml))
    response.headers['Content-Type'] = 'application/xml'
    return response


@app.route('/robots.txt')
def robots():
    lines = ['User-agent: *', 'Allow: /', 'Disallow: /admin/', 'Disallow: /admin/login',
             '', 'Sitemap: https://www.aviagreene.com/sitemap.xml']
    response = make_response('\n'.join(lines))
    response.headers['Content-Type'] = 'text/plain'
    return response


# ─── Init ─────────────────────────────────────────────────────────────────────

with app.app_context():
    db.create_all()
    if BlogPost.query.count() == 0:
        sample_posts = [
            BlogPost(title='AviaGreene Expands Ground Handling Network to East Africa',
                slug='ground-handling-east-africa',
                excerpt='AviaGreene Solutions announces a strategic expansion of its ground handling operations to key East African hubs.',
                content='AviaGreene Solutions is proud to announce a major expansion of our ground handling capabilities across East Africa.\n\nOur teams are now operational at Jomo Kenyatta International Airport (Nairobi), Entebbe International Airport and Julius Nyerere International Airport (Dar es Salaam).',
                category='News', is_published=True),
            BlogPost(title='Understanding Overflight & Landing Permits: A Guide for Operators',
                slug='overflight-permits-guide',
                excerpt='Navigating overflight permits, landing clearances and diplomatic rights can be complex. Our experts break it down.',
                content='For operators, securing the right permits at the right time can make or break a mission.\n\nOverflight permits are required when your aircraft transits through a foreign country\'s airspace.',
                category='Insights', is_published=True),
            BlogPost(title='Excellence in Motion: The AviaGreene Commitment',
                slug='aviagreene-commitment',
                excerpt='What sets AviaGreene apart is not just what we do — it is how we do it.',
                content='At AviaGreene Solutions, our tagline is not a marketing slogan — it is a daily operational standard.',
                category='Company', is_published=True),
        ]
        for p in sample_posts:
            db.session.add(p)
        db.session.commit()

    if Testimonial.query.count() == 0:
        sample_testimonials = [
            Testimonial(name='Oluwaseun Adeyemi', title='VP Operations, Pan-African Holdings',
                body='AviaGreene handled our executive charter from Lagos to Nairobi with flawless precision.', status='approved'),
            Testimonial(name='Capt. Emeka Nwosu', title='Flight Operations Manager',
                body='The permit team is in a class of their own. What would take our internal team weeks, AviaGreene resolves in 48 hours.', status='approved'),
            Testimonial(name='Aisha Mahmoud', title='Director, Diplomatic Affairs',
                body='We rely on AviaGreene for all our diplomatic flight logistics.', status='approved'),
        ]
        for t in sample_testimonials:
            db.session.add(t)
        db.session.commit()


if __name__ == '__main__':
    app.run(debug=True)
