from flask import Blueprint, jsonify, request, session, send_file
from werkzeug.utils import secure_filename
from database.db import db
from routes.auth import login_required
import os
import uuid
from datetime import datetime
import mimetypes

# ✅ Only ONE blueprint definition
files_bp = Blueprint('files', __name__, url_prefix='/api/files')

# Configuration
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {
    'images': {'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp'},
    'documents': {'pdf', 'doc', 'docx', 'txt', 'xls', 'xlsx', 'ppt', 'pptx'},
    'audio': {'mp3', 'wav', 'ogg', 'm4a'},
    'video': {'mp4', 'webm', 'avi', 'mov'},
    'archives': {'zip', 'rar', '7z', 'tar', 'gz'}
}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

# Flatten all allowed extensions
ALL_ALLOWED = set()
for extensions in ALLOWED_EXTENSIONS.values():
    ALL_ALLOWED.update(extensions)


def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALL_ALLOWED


def get_file_type(filename):
    """Determine file type category"""
    ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
    
    for category, extensions in ALLOWED_EXTENSIONS.items():
        if ext in extensions:
            return category
    return 'other'


def get_unique_filename(original_filename):
    """Generate unique filename while preserving extension"""
    ext = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else ''
    unique_name = f"{uuid.uuid4().hex}_{int(datetime.now().timestamp())}"
    return f"{unique_name}.{ext}" if ext else unique_name


# =====================================================
# UPLOAD FILE
# =====================================================
@files_bp.route('/upload', methods=['POST'])
@login_required
def upload_file():
    """Upload a file (image, document, etc.)"""
    try:
        current_user_id = session.get('user_id')
        
        # Check if file is in request
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': 'No file provided'}), 400
        
        file = request.files['file']
        
        # Check if file is selected
        if file.filename == '':
            return jsonify({'success': False, 'error': 'No file selected'}), 400
        
        # Validate file type
        if not allowed_file(file.filename):
            return jsonify({'success': False, 'error': 'File type not allowed'}), 400
        
        # Check file size
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)  # Reset pointer
        
        if file_size > MAX_FILE_SIZE:
            return jsonify({'success': False, 'error': 'File too large (max 50MB)'}), 400
        
        # Create upload directory if it doesn't exist
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        
        # Generate unique filename
        original_filename = secure_filename(file.filename)
        unique_filename = get_unique_filename(original_filename)
        file_path = os.path.join(UPLOAD_FOLDER, unique_filename)
        
        # Save file
        file.save(file_path)
        
        # Get file info
        file_type = get_file_type(original_filename)
        mime_type = mimetypes.guess_type(original_filename)[0] or 'application/octet-stream'
        
        print(f"✅ File uploaded: {unique_filename} ({file_size} bytes, type: {file_type})")
        
        return jsonify({
            'success': True,
            'file': {
                'filename': unique_filename,
                'original_name': original_filename,
                'path': file_path,
                'size': file_size,
                'type': file_type,
                'mime_type': mime_type,
                'url': f'/api/files/download/{unique_filename}'
            }
        })
    
    except Exception as e:
        print(f"✗ Error uploading file: {e}")
        import traceback
        print(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e)}), 500
@files_bp.route('/download/<filename>/<original_name>', methods=['GET'])
@login_required
def download_file_with_name(filename, original_name):
    """Download a file with its original name"""
    try:
        filename = secure_filename(filename)
        original_name = secure_filename(original_name)
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        mime_type = mimetypes.guess_type(original_name)[0] or 'application/octet-stream'
        
        return send_file(
            file_path,
            mimetype=mime_type,
            as_attachment=True,
            download_name=original_name
        )
    
    except Exception as e:
        print(f"✗ Error downloading file: {e}")
        return jsonify({'error': str(e)}), 500

# =====================================================
# DOWNLOAD/VIEW FILE
# =====================================================
@files_bp.route('/download/<filename>', methods=['GET'])
@login_required
def download_file(filename):
    """Download or view a file"""
    try:
        # Secure the filename
        filename = secure_filename(filename)
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        
        # Check if file exists
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        # Get mime type
        mime_type = mimetypes.guess_type(filename)[0] or 'application/octet-stream'
        
        # Send file
        return send_file(
            file_path,
            mimetype=mime_type,
            as_attachment=False,  # Display in browser if possible
            download_name=filename
        )
    
    except Exception as e:
        print(f"✗ Error downloading file: {e}")
        return jsonify({'error': str(e)}), 500


# =====================================================
# GET FILE INFO
# =====================================================
@files_bp.route('/info/<filename>', methods=['GET'])
@login_required
def get_file_info(filename):
    """Get information about a file"""
    try:
        filename = secure_filename(filename)
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        file_size = os.path.getsize(file_path)
        file_type = get_file_type(filename)
        mime_type = mimetypes.guess_type(filename)[0] or 'application/octet-stream'
        
        return jsonify({
            'success': True,
            'file': {
                'filename': filename,
                'size': file_size,
                'type': file_type,
                'mime_type': mime_type,
                'url': f'/api/files/download/{filename}'
            }
        })
    
    except Exception as e:
        print(f"✗ Error getting file info: {e}")
        return jsonify({'error': str(e)}), 500


# =====================================================
# DELETE FILE (Optional - for cleanup)
# =====================================================
@files_bp.route('/delete/<filename>', methods=['DELETE'])
@login_required
def delete_file(filename):
    """Delete a file (admin or file owner only)"""
    try:
        filename = secure_filename(filename)
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        # Delete the file
        os.remove(file_path)
        
        print(f"✅ File deleted: {filename}")
        return jsonify({'success': True, 'message': 'File deleted'})
    
    except Exception as e:
        print(f"✗ Error deleting file: {e}")
        return jsonify({'error': str(e)}), 500