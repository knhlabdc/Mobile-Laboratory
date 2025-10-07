from flask import Flask, render_template, request, redirect, url_for, flash, session, make_response
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date
from werkzeug.security import generate_password_hash, check_password_hash
import io, csv, os

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET', 'change-this-secret')

# DATABASE configuration: use DATABASE_URL if provided (Render), else default to local sqlite
db_url = os.getenv('DATABASE_URL', 'sqlite:///lab_system.db')
if db_url.startswith('postgres://'):
    db_url = db_url.replace('postgres://', 'postgresql://', 1)
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    number = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    age = db.Column(db.String(20), nullable=True)
    gender = db.Column(db.String(20), nullable=True)
    branch = db.Column(db.String(50), nullable=True)
    date_tested = db.Column(db.String(30), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    categories = db.relationship('TestCategory', backref='patient', cascade='all, delete-orphan', lazy=True)

class TestCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(120), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    results = db.relationship('TestResult', backref='category', cascade='all, delete-orphan', lazy=True)

class TestResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey('test_category.id'), nullable=False)
    test_name = db.Column(db.String(200), nullable=False)
    result_value = db.Column(db.String(200), nullable=True)
    unit = db.Column(db.String(50), nullable=True)
    status = db.Column(db.String(20), nullable=True)

BRANCHES = [
    ("L2","Laod Chendaan"),("L3","Tangguyob"),("L4","Airport Road"),("L5","Paoay Road"),
    ("Bacarra","Bacarra"),("Pasuquin","Pasuquin"),("Nalupta - Batac","Nalupta - Batac"),("San Nicolas","San Nicolas")
]

CATEGORIES = {
    "Clinical Chemistry": [("Triglyceride","mg/dl"),("Total Cholesterol","mg/dl"),("HDL","mg/dl"),("LDL","mg/dl"),
                           ("FBS","mg/dl"),("Random Blood Sugar","mg/dl"),("Creatinine","mg/dl"),("Blood Uric Acid","mg/dl"),
                           ("Blood Urea Nitrogen","mg/dl"),("SGOT/AST","IU/L"),("SGPT/ALT","IU/L"),("Sodium","mEq/L"),
                           ("Potassium","mEq/L"),("Chloride","mEq/L"),("Calcium","mg/dl"),("HBA1C","%")],
    "Hematology":[("Hemoglobin","g/dl"),("Hematocrit","%"),("RBC Count","10^6/uL"),("WBC Count","/uL"),
                  ("Neutrophils","%"),("Lymphocytes","%"),("Monocytes","%"),("Eosinophils","%"),("Basophils","%"),("Platelets","/uL"),
                  ("CT","sec"),("BT","min"),("Blood Type","")],
    "Clinical Microscopy":[("Color",""),("Transparency",""),("Glucose",""),("Protein",""),("pH",""),("Specific Gravity",""),
                           ("WBC",""),("RBC",""),("Epithelial Cells",""),("Amorphous Urates/Phosphates",""),("Mucus Threads",""),("Bacteria",""),("Others","")],
    "Fecalysis":[("Color",""),("Consistency",""),("WBC",""),("RBC",""),("Ova or Parasite",""),("Fat Globule",""),("Others","")],
    "Serology":[("TSH","uIU/mL"),("T4","ug/dL"),("T3","ng/mL"),("PSA","ng/mL"),("NS1",""),("IgG",""),("IgM","")]
}

with app.app_context():
    db.create_all()
    if not Employee.query.filter_by(email='admin@mobile.com').first():
        admin = Employee(email='admin@mobile.com', password=generate_password_hash('admin123'))
        db.session.add(admin); db.session.commit()

def require_login():
    return 'user' in session

@app.route('/', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        pwd = request.form['password']
        user = Employee.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, pwd):
            session['user'] = user.email
            return redirect(url_for('dashboard'))
        flash('Invalid credentials','danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

# remaining routes omitted for brevity - templates included in ZIP provide full UI
@app.route('/dashboard')
def dashboard():
    if not require_login(): return redirect(url_for('login'))
    q = request.args.get('q','').strip()
    branches = BRANCHES
    if q:
        patients = Patient.query.filter(Patient.name.ilike(f"%{q}%")).order_by(Patient.date_tested.desc(), Patient.number).all()
    else:
        patients = Patient.query.order_by(Patient.date_tested.desc(), Patient.number).all()
    return render_template('dashboard.html', branches=branches, patients=patients, q=q)

@app.route('/add_patient', methods=['GET','POST'])
def add_patient():
    if not require_login(): return redirect(url_for('login'))
    if request.method == 'POST':
        name = request.form['name']
        age = request.form.get('age') or None
        gender = request.form.get('gender') or None
        branch = request.form.get('branch') or None
        date_tested = request.form.get('date_tested') or date.today().isoformat()
        last = db.session.query(db.func.max(Patient.number)).filter(Patient.branch==branch, Patient.date_tested==date_tested).scalar() or 0
        number = int(last) + 1
        p = Patient(number=number, name=name, age=age, gender=gender, branch=branch, date_tested=date_tested)
        db.session.add(p); db.session.commit()
        flash('Patient added','success')
        return redirect(url_for('patient_view', patient_id=p.id))
    return render_template('add_patient.html', branches=BRANCHES)

@app.route('/patient/<int:patient_id>')
def patient_view(patient_id):
    if not require_login(): return redirect(url_for('login'))
    p = Patient.query.get_or_404(patient_id)
    categories = TestCategory.query.filter_by(patient_id=p.id).order_by(TestCategory.created_at.desc()).all()
    return render_template('patient_view.html', patient=p, categories=categories)

if __name__ == '__main__':
    print('App ready. DB URL:', app.config['SQLALCHEMY_DATABASE_URI'])
    app.run(debug=True)
