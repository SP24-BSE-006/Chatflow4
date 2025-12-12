from flask import Flask, render_template, session, redirect, url_for, flash, request, jsonify
from flask_socketio import SocketIO
from database.db import db
from routes.auth import auth_bp, login_required
from routes.contacts import contacts_bp
from routes.messages import messages_bp
from routes.groups import groups_bp
from routes.files import files_bp  # ✅ File sharing support
from socketio_events import register_socketio_events
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Create Flask app
app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'your-secret-key-change-this')

# Configure upload folder
UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max file size

# Create upload directory if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Initialize Socket.IO with proper session handling
socketio = SocketIO(app, 
                    cors_allowed_origins="*", 
                    async_mode='threading',
                    logger=False, 
                    engineio_logger=False,
                    ping_timeout=60,
                    ping_interval=25,
                    max_http_buffer_size=50 * 1024 * 1024)  # 50MB for file uploads

# Register blueprints
app.register_blueprint(auth_bp)
app.register_blueprint(contacts_bp)
app.register_blueprint(messages_bp)
app.register_blueprint(groups_bp)
app.register_blueprint(files_bp)  # ✅ File sharing routes

# Register Socket.IO events
register_socketio_events(socketio)

# DEBUG: Print all registered routes
print("\n=== REGISTERED ROUTES ===")
for rule in app.url_map.iter_rules():
    print(f"{rule.endpoint}: {rule.rule}")
print("========================\n")


# =====================================================
# DATABASE CONNECTION
# =====================================================

@app.before_request
def before_request():
    """Ensure database connection is active"""
    pass  # Connection pool handles this automatically


# =====================================================
# MAIN ROUTES
# =====================================================

@app.route('/')
def index():
    """Redirect to login or dashboard based on session"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('auth.login'))


@app.route('/dashboard')
@login_required
def dashboard():
    """User dashboard - shows chats and contacts"""
    user_id = session.get('user_id')
    username = session.get('username')
    
    return render_template('dashboard.html', user_id=user_id, username=username)


# =====================================================
# ERROR HANDLERS
# =====================================================

@app.errorhandler(404)
def not_found_error(error):
    """Handle 404 errors"""
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Not found'}), 404
    return "404 - Page Not Found", 404


@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors"""
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Internal server error'}), 500
    return "500 - Internal Server Error", 500


@app.errorhandler(413)
def request_entity_too_large(error):
    """Handle file too large error"""
    if request.path.startswith('/api/'):
        return jsonify({'error': 'File too large. Maximum size is 50MB'}), 413
    return "413 - File Too Large", 413


# =====================================================
# APP CONTEXT AND SHUTDOWN
# =====================================================

@app.teardown_appcontext
def close_connection(exception):
    """Close database connection on app shutdown"""
    try:
        if db and db.connection and db.connection.is_connected():
            db.disconnect()
    except:
        pass


# =====================================================
# RUN APPLICATION
# =====================================================

if __name__ == '__main__':
    # Connect to database on startup
    db.connect()
    
    print("\n" + "="*50)
    print("🚀 MESSAGING APP STARTING")
    print("="*50)
    print(f"📁 Upload folder: {UPLOAD_FOLDER}")
    print(f"📦 Max file size: 50MB")
    print(f"🌐 Server: http://0.0.0.0:5000")
    print("="*50 + "\n")
    
    # Run Flask app with Socket.IO
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)