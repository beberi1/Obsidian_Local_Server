# To install dependencies
# pip install -r requirements.txt

from flask import Flask, send_from_directory, render_template, jsonify, abort, send_file, request
import os
import zipfile
import io
import markdown
import re
import urllib.parse
from werkzeug.utils import safe_join

app = Flask(__name__)

VAULT_DIR = '/home/kai/Documents/plans'

def sanitize(text):
    return text.encode('utf-8', 'ignore').decode('utf-8')

def find_file_in_vault(filename):
    """ძებნის ფაილს მთელ Vault-ში (საჭიროა სურათებისთვის)"""
    for root, _, files in os.walk(VAULT_DIR):
        if filename in files:
            return os.path.relpath(os.path.join(root, filename), VAULT_DIR)
    return None

def convert_obsidian_syntax(text):
    # სურათები: ![[image.png]]
    text = re.sub(r'!\[\[(.*?)\]\]', lambda m: f'<img src="/serve/{urllib.parse.quote(m.group(1))}" alt="{m.group(1)}" style="max-width:100%; border-radius:8px;">', text)
    
    # ლინკები: [[Note Name|Alias]]
    def replace_link(match):
        content = match.group(1)
        target, alias = content.split('|', 1) if '|' in content else (content, content)
        if not target.endswith('.md') and '.' not in target:
            target += '.md'
        encoded_target = urllib.parse.quote(target)
        return f'<a class="obsidian-link" href="#" onclick="loadFile(\'{encoded_target}\'); return false;">{alias}</a>'
    
    text = re.sub(r'(?<!!)\[\[(.*?)\]\]', replace_link, text)
    text = re.sub(r'- \[\s\] ', r'- <input type="checkbox" disabled> ', text)
    text = re.sub(r'- \[x\] ', r'- <input type="checkbox" checked disabled> ', text)
    return text

@app.route('/')
def index():
    root_files = []
    directory_structure = []
    for root, dirs, files in os.walk(VAULT_DIR):
        rel_dir = sanitize(os.path.relpath(root, VAULT_DIR))
        if rel_dir == "." or rel_dir == "":
            rel_dir = ""
            root_files = sorted([sanitize(f) for f in files])
        else:
            directory_structure.append((
                rel_dir, 
                sorted([sanitize(d) for d in dirs]), 
                sorted([sanitize(f) for f in files])
            ))
    return render_template('index.html', root_files=root_files, directory_structure=sorted(directory_structure))

@app.route('/view/<path:filename>')
def view_file(filename):
    file_path = safe_join(VAULT_DIR, filename)
    if not os.path.isfile(file_path):
        abort(404)
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        if filename.endswith('.md'):
            content = convert_obsidian_syntax(content)
            content = markdown.markdown(content, extensions=['extra', 'nl2br'])
        return jsonify({"content": content})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/serve/<path:filename>')
def serve_file(filename):
    # ჯერ ვამოწმებთ პირდაპირ გზას, თუ არ არის - ვძებნით სახელით
    direct_path = safe_join(VAULT_DIR, filename)
    if os.path.exists(direct_path):
        return send_from_directory(VAULT_DIR, filename)
    
    actual_path = find_file_in_vault(os.path.basename(filename))
    if actual_path:
        return send_from_directory(VAULT_DIR, actual_path)
    abort(404)

@app.route('/search')
def search():
    query = request.args.get('q', '').lower()
    if not query:
        return jsonify([])
    results = []
    for root, _, files in os.walk(VAULT_DIR):
        for file in files:
            if file.endswith('.md'):
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, VAULT_DIR)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        if query in content.lower():
                            idx = content.lower().find(query)
                            start = max(0, idx - 30)
                            end = min(len(content), idx + 30)
                            snippet = content[start:end].replace('\n', ' ')
                            results.append({"path": rel_path, "snippet": f"...{snippet}..."})
                except:
                    continue
    return jsonify(results)

@app.route('/download/<path:filename>')
def download_file(filename):
    return send_from_directory(VAULT_DIR, filename, as_attachment=True)

@app.route('/download_directory/<path:dirname>')
def download_directory(dirname):
    dir_path = safe_join(VAULT_DIR, dirname)
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        for root, _, files in os.walk(dir_path):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, VAULT_DIR)
                zip_file.write(file_path, arcname)
    zip_buffer.seek(0)
    return send_file(zip_buffer, as_attachment=True, download_name=f"{dirname}.zip", mimetype="application/zip")

@app.route('/download_all')
def download_all():
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        for root, _, files in os.walk(VAULT_DIR):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, VAULT_DIR)
                zip_file.write(file_path, arcname)
    zip_buffer.seek(0)
    return send_file(zip_buffer, as_attachment=True, download_name="vault.zip", mimetype="application/zip")

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000, debug=True)
