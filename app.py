from flask import Flask, render_template, request, jsonify, session, send_from_directory
import os, json
import cv2
import numpy as np
import pydicom

app = Flask(__name__)
app.secret_key = "medical_ai_secure_key"

# ---------------- FOLDERS ----------------
UPLOAD_FOLDER = "uploads"
MASK_FOLDER = "annotations/masks"
POLY_FOLDER = "annotations/polygons"
COORD_FOLDER = "annotations/coordinates"
USER_FILE = "users.json"
DONE_FILE = "done.json"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(MASK_FOLDER, exist_ok=True)
os.makedirs(POLY_FOLDER, exist_ok=True)
os.makedirs(COORD_FOLDER, exist_ok=True)

# ---------------- USERS ----------------
def load_users():
    if not os.path.exists(USER_FILE):
        return {}
    with open(USER_FILE, "r") as f:
        return json.load(f)

def save_users(users):
    with open(USER_FILE, "w") as f:
        json.dump(users, f)

# ---------------- DONE ----------------
def load_done():
    if not os.path.exists(DONE_FILE):
        return []
    with open(DONE_FILE, "r") as f:
        return json.load(f)

def save_done(data):
    with open(DONE_FILE, "w") as f:
        json.dump(data, f)

# ---------------- HOME ----------------
@app.route('/')
def home():
    return render_template("index.html")

# ---------------- REGISTER ----------------
@app.route('/register', methods=['POST'])
def register():
    data = request.json
    users = load_users()

    u = data.get("username","").strip()
    e = data.get("email","").strip()
    p = data.get("password","").strip()

    if not u or not e or not p:
        return jsonify({"status":"error","msg":"Fill all fields"})

    if u in users:
        return jsonify({"status":"error","msg":"User exists"})

    users[u] = {"email": e, "password": p}
    save_users(users)

    return jsonify({"status":"success","msg":"Registered"})

# ---------------- LOGIN ----------------
@app.route('/login', methods=['POST'])
def login():
    data = request.json
    users = load_users()

    u = data.get("username","").strip()
    p = data.get("password","").strip()

    if not u or not p:
        return jsonify({"status":"error","msg":"Fill all fields"})

    if u not in users:
        return jsonify({"status":"error","msg":"User not found"})

    if users[u]["password"] != p:
        return jsonify({"status":"error","msg":"Wrong password"})

    session["user"] = u
    return jsonify({"status":"success","msg":"Login success"})

# ---------------- UPLOAD ----------------
@app.route('/upload', methods=['POST'])
def upload():
    file = request.files['file']
    filename = file.filename

    path = os.path.join(UPLOAD_FOLDER, filename)
    file.save(path)

    # DICOM SUPPORT
    if filename.lower().endswith(".dcm"):
        dicom = pydicom.dcmread(path)
        img = dicom.pixel_array.astype(np.float32)
        img = (img - img.min()) / (img.max() - img.min())
        img = (img * 255).astype(np.uint8)
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)

        filename = filename.replace(".dcm", ".png")
        path = os.path.join(UPLOAD_FOLDER, filename)
        cv2.imwrite(path, img)

    return jsonify({"filename": filename, "url": "/uploads/" + filename})

# ---------------- SERVE IMAGE ----------------
@app.route('/uploads/<filename>')
def serve(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

# ---------------- SAVE ANNOTATION ----------------
@app.route('/save', methods=['POST'])
def save():
    data = request.json
    points = data["points"]
    filename = data["filename"]

    img = cv2.imread(os.path.join(UPLOAD_FOLDER, filename))
    pts = np.array(points, np.int32)

    mask = np.zeros(img.shape[:2], np.uint8)
    cv2.fillPoly(mask, [pts], 255)

    cv2.imwrite(os.path.join(MASK_FOLDER, filename+"_mask.png"), mask)

    poly = img.copy()
    cv2.polylines(poly, [pts], True, (0,255,255), 2)

    for i,p in enumerate(points):
        x,y = int(p[0]), int(p[1])
        cv2.circle(poly,(x,y),4,(0,0,255),-1)
        cv2.putText(poly,str(i+1),(x+5,y-5),
                    cv2.FONT_HERSHEY_SIMPLEX,0.6,(255,255,255),2)

    cv2.imwrite(os.path.join(POLY_FOLDER, filename+"_poly.png"), poly)

    with open(os.path.join(COORD_FOLDER, filename+".json"), "w") as f:
        json.dump(points, f)

    # MARK DONE
    done = load_done()
    if filename not in done:
        done.append(filename)
        save_done(done)

    return jsonify({"status":"saved"})

# ---------------- RUN ----------------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)