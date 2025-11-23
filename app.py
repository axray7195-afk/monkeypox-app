from flask import Flask, request, jsonify, render_template, redirect, url_for, session, flash
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing.image import load_img, img_to_array
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import smtplib as s
import numpy as np
import mysql.connector
import os
from datetime import datetime
import json

app = Flask(__name__)
app.secret_key = 'monkeypox'

# Load trained model
model = load_model('model.h5')
class_labels = ['Chickenpox', 'Measles', 'Monkeypox', 'Normal']

UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# MySQL DB config
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'monkeydb'
}

def get_db_connection():
    return mysql.connector.connect(**db_config)

# Database initialization
def initialize_database():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(255),
            email VARCHAR(255) UNIQUE,
            password VARCHAR(255),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS predictions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            filename VARCHAR(255),
            prediction VARCHAR(50),
            probability FLOAT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    conn.commit()
    cursor.close()
    conn.close()

initialize_database()

# -------------------------------
# Treatment & Home Remedies
# ------------------------------
treatment_details = {
    "Monkeypox": {
        "medical_advice": "Monkeypox spreads through close contact. Keep isolated and hydrated.",
        "home_remedies": [
            "Drink plenty of fluids",
            "Apply calamine lotion to rashes",
            "Use cold compress for irritation",
            "Take paracetamol for fever",
            "Keep the skin clean and dry",
            "Avoid scratching blisters",
            "Wear loose cotton clothes",
            "Take warm oatmeal baths",
            "Eat soft, easy-to-digest foods"
        ]
    },
    "Chickenpox": {
        "medical_advice": "Chickenpox causes itchy blisters. Avoid scratching and maintain hygiene.",
        "home_remedies": [
            "Neem bath",
            "Oatmeal bath",
            "Apply calamine lotion",
            "Warm turmeric milk",
            "Keep nails trimmed",
            "Use baking soda paste on rashes",
            "Drink plenty of water",
            "Eat vitamin C-rich fruits"
        ]
    },
    "Measles": {
        "medical_advice": "Measles is highly contagious. Keep isolated and monitor fever.",
        "home_remedies": [
            "Eat Vitamin A foods",
            "Drink warm water",
            "Use a humidifier",
            "Honey with warm water",
            "Cool compress for fever",
            "Rest in a low-light room",
            "Eat soups and broths"
        ]
    },
    "Normal": {
        "medical_advice": "No major infection detected. Maintain healthy skin routine.",
        "home_remedies": [
            "Clean your skin daily",
            "Use moisturizer twice a day",
            "Drink enough water",
            "Avoid harsh soap",
            "Use aloe vera gel",
            "Keep skin clean after sweating"
        ]
    }
}


# Email alert
def send_email(subject, body, recipients):
    try:
        ob = s.SMTP("smtp.gmail.com", 587)
        ob.starttls()
        sender_email = "projectsfind2022@gmail.com"
        app_password = "fxgzjgjryisptjun"
        ob.login(sender_email, app_password)
        message = f"Subject: {subject}\n\n{body}"
        ob.sendmail(sender_email, recipients, message)
    except:
        pass
    finally:
        try: ob.quit()
        except: pass


# ---------------------------
# ROUTES
# ---------------------------

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/graphs')
def graphs():
    return render_template('graphs.html')

# ---------------------------
# SIGNUP
# ---------------------------
@app.route('/signup', methods=['GET','POST'])
def signup():
    if request.method == "POST":
        username = request.form['username']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        if cursor.fetchone():
            flash("Email already exists!", "warning")
        else:
            cursor.execute(
                "INSERT INTO users (username,email,password) VALUES (%s,%s,%s)",
                (username,email,password)
            )
            conn.commit()
            flash("Signup successful. Please login.","success")
        cursor.close()
        conn.close()
        return redirect(url_for('login'))

    return render_template('signup.html')

# ---------------------------
# LOGIN
# ---------------------------
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == "POST":
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE username=%s", (username,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('upload'))
        else:
            flash("Wrong username or password","danger")

    return render_template('login.html')

# ---------------------------
# LOGOUT
# ---------------------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# ---------------------------
# UPLOAD + PREDICT
# ---------------------------
@app.route("/upload", methods=["GET", "POST"])
def upload():
    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":
        file = request.files["image"]
        if file:
            filename = secure_filename(file.filename)
            filepath = os.path.join("static/uploads", filename)
            file.save(filepath)

            # Load and preprocess image
            img = load_img(filepath, target_size=(224, 224))
            img_array = img_to_array(img)
            img_array = np.expand_dims(img_array, axis=0)
            img_array = img_array / 255.0

            # Predict
            prediction = model.predict(img_array)
            probability = np.max(prediction) * 100
            label_index = np.argmax(prediction)

            classes = ["Chickenpox", "Measles", "Monkeypox", "Normal"]
            label = classes[label_index]
            formatted_prob = round(probability, 2)

            # TREATMENT DETAILS
            treatment_details = {
                "Monkeypox": {
                    "medical_advice": "Monkeypox spreads through close contact. Isolate, stay hydrated.",
                    "home_remedies": [
                        "Drink plenty of fluids",
                        "Use calamine lotion on rashes",
                        "Take rest",
                        "Avoid skin scratching",
                        "Take paracetamol for fever"
                    ]
                },
                "Chickenpox": {
                    "medical_advice": "Chickenpox causes itchy blisters. Avoid picking them.",
                    "home_remedies": [
                        "Neem bath",
                        "Oatmeal bath",
                        "Calamine lotion",
                        "Cold compress",
                        "Drink warm turmeric milk"
                    ]
                },
                "Measles": {
                    "medical_advice": "Measles spreads through air. Keep patient isolated.",
                    "home_remedies": [
                        "Vitamin A rich food",
                        "Warm water baths",
                        "Honey with warm water",
                        "Stay hydrated"
                    ]
                },
                "Normal": {
                    "medical_advice": "No skin disease detected.",
                    "home_remedies": [
                        "Maintain hygiene",
                        "Moisturize skin daily"
                    ]
                }
            }

            details = treatment_details.get(label, {})

            # RESULT OBJECT SENT TO HTML
            result = {
                "filename": filename,
                "label": label,
                "probability": formatted_prob,
                "medical_advice": details.get("medical_advice", "No advice available."),
                "home_remedies": details.get("home_remedies", [])
            }

            return render_template("result.html", result=result)

    return render_template("upload.html")


    return render_template('upload.html')


# ---------------------------
# USER DASHBOARD
# ---------------------------
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT prediction, COUNT(*) AS cnt
        FROM predictions
        WHERE user_id=%s
        GROUP BY prediction
    """, (user_id,))
    rows = cursor.fetchall()
    counts = {r['prediction']: r['cnt'] for r in rows}
    total = sum(counts.values()) if counts else 0

    cursor.execute("""
        SELECT filename, prediction, probability, created_at
        FROM predictions
        WHERE user_id=%s
        ORDER BY created_at DESC
        LIMIT 5
    """, (user_id,))
    recent = cursor.fetchall()

    last_label = recent[0]['prediction'] if recent else None
    advice = treatment_details[last_label] if last_label else None

    cursor.close()
    conn.close()

    return render_template(
        "dashboard.html",
        counts=counts,
        total_predictions=total,
        recent=recent,
        advice=advice,
        username=session['username']
    )

# ---------------------------
# ADMIN DASHBOARD
# ---------------------------
@app.route('/admin', methods=['GET','POST'])
def admin_login():
    if request.method == "POST":
        if request.form['username']=="admin" and request.form['password']=="admin":
            session['admin_logged_in']=True
            return redirect(url_for('admin_dashboard'))
        else:
            flash("Invalid credentials","danger")

    return render_template("admin_login.html")

@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT prediction, COUNT(*) AS cnt
        FROM predictions
        GROUP BY prediction
    """)
    rows = cursor.fetchall()
    counts = {r['prediction']: r['cnt'] for r in rows}
    total = sum(counts.values()) if counts else 0

    cursor.execute("""
        SELECT p.filename,p.prediction,p.created_at,u.username
        FROM predictions p
        JOIN users u ON p.user_id=u.id
        WHERE p.prediction='Monkeypox'
        ORDER BY created_at DESC LIMIT 10
    """)
    recent = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "admin_dashboard.html",
        counts=counts,
        total=total,
        recent=recent
    )

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))


# ---------------------------
# START
# ---------------------------
if __name__ == "__main__":
    app.run(debug=True)
