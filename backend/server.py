from flask import Flask, request, jsonify
import requests 
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from urllib.parse import quote_plus
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from datetime import datetime
import os
from google.cloud import storage
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = "/home/mydeen0302/Projects/flask+react/gcp-json-468117-9cba7bee6726.json"


app = Flask(__name__)
CORS(app)

password = quote_plus('Mydeen0302@')
app.config['SQLALCHEMY_DATABASE_URI'] = f'postgresql://mydeen:{password}@localhost:5432/mydb'

app.config['JWT_SECRET_KEY'] = 'alpha@zone'
jwt = JWTManager(app)

BUCKET_NAME = "dsstorage_1"

def allowed_file(filename):
    return os.path.splitext(filename)[1].lower() == '.csv'

db = SQLAlchemy(app)

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

class DatasetEntry(db.Model):
    __tablename__ = 'datasetentries'
    doc_id = db.Column(db.Integer, primary_key=True)
    dataset_name = db.Column(db.String(80), nullable=False)
    user_id =db.Column(db.Integer,db.ForeignKey('users.id'))
    status_code = db.Column(db.Integer, default=0)
    created_time  = db.Column(db.DateTime, default=datetime.utcnow) 
    metrics = db.relationship('MetricsEntry', backref='dataset', uselist=False)

class MetricsEntry(db.Model):
    __tablename__  = 'metrics'
    metrics_id = db.Column(db.Integer,primary_key=True)
    metrics = db.Column(db.JSON,nullable=False)
    doc_id =db.Column(db.Integer,db.ForeignKey('datasetentries.doc_id'))
    
@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    name = data.get('username')
    password = data.get('password')
    if not name or not password:
        return "Username and password are required", 400
    if User.query.filter_by(name=name).first():
        return "Username already exists", 400
    hashed_password = generate_password_hash(password)
    new_user = User(name=name, password=hashed_password)
    db.session.add(new_user)
    db.session.commit()

    return "User registered successfully", 201


@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    name = data.get('username')
    password = data.get('password')
    user = User.query.filter_by(name=name).first()
    if user and check_password_hash(user.password, password):
        access_token = create_access_token(identity=str(user.id)) 
        return {'access_token': access_token , 'user_id':user.id}, 200
    return {"message": "Invalid username or password"}, 401


@app.route('/upload', methods=['POST'])
@jwt_required()
def upload_file():
    file = request.files.get('file')
    user_id =request.form.get('user_id')
    if not file or file.filename == '':
        return jsonify({'message': 'No selected file'}), 400

    if not allowed_file(file.filename):
        return jsonify({'message': 'Invalid file type'}), 400

    filename = secure_filename(file.filename)
    file_name_without_type = filename.rsplit('.', 1)[0]

    try:
        storage_client = storage.Client()
        bucket = storage_client.bucket(BUCKET_NAME)
        blob = bucket.blob(filename)
        blob.upload_from_file(file, content_type=file.content_type)
        new_dataset_entry = DatasetEntry(dataset_name=file_name_without_type,user_id = user_id)
        db.session.add(new_dataset_entry)
        db.session.commit()
        doc_id = new_dataset_entry.doc_id
        url = "http://localhost:5000/toairflow"
        load = {'doc_id': doc_id}
        response = requests.post(url, json=load)
        return jsonify({'message': 'File uploaded successfully'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/protected', methods=['GET'])
@jwt_required()
def protected():
     user_id_str = get_jwt_identity()
     user_id = int(user_id_str)
     user = User.query.get(user_id)
     if not user:
        return jsonify(message="User not found"), 401
     return jsonify(message=f"Hello, {user.name}! You accessed a protected route.")

@app.route('/metrics', methods=['POST'])
def store_metrics():
    try:
        data = request.get_json() 
        metrics = data.get('metrics')
        status = data.get('status')
        doc_id = data.get('doc_id')
        if not metrics :
            return jsonify({'error': 'mterics not computed'}), 400
        if not doc_id :
             return jsonify({'error': 'doc_id is required'}), 400
        new_metric = MetricsEntry(metrics=metrics,doc_id=doc_id)
        db.session.add(new_metric)
        db.session.commit()
        dataset = DatasetEntry.query.get(doc_id)
        if dataset:
            dataset.status_code = status
            db.session.commit()
        return jsonify({'message': 'Metrics stored successfully', 'metrics': metrics}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500
@app.route('/history', methods=['GET'])
@jwt_required()
def return_history():
    try:
        user_id = request.args.get('user_id')
        if not user_id:
            return jsonify({'message': 'user_id is required'}), 400
        datasets = DatasetEntry.query.filter_by(user_id=user_id).all()
        dataset_list = []
        for d in datasets:
            metrics_data = d.metrics.metrics if d.metrics else {"not computed yet"}
            dataset_list.append({
                "dataset_name": d.dataset_name,
                "status_code": 'not started' if d.status_code == 0 else 'finish',
                "metrics": metrics_data
            })
        return jsonify({'message': 'entries sent', 'datasets': dataset_list})
    except Exception as e:
        print('Error in /history:', e)
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/todo', methods=['GET'])
def return_todo():
    dataset = DatasetEntry.query \
        .filter(DatasetEntry.status_code == 0) \
        .order_by(DatasetEntry.created_time) \
        .first()
    if dataset:
        print(f"Returning doc_id: {dataset.doc_id}") 
        return jsonify({"doc_id": dataset.doc_id, "dataset_name": dataset.dataset_name})
    else:
        print("No unprocessed dataset found") 
        return jsonify({'message': 'No data found'}), 404

if __name__ =="__main__":
    # with app.app_context():
    #     DatasetEntry.__table__.create(db.engine)
    #     MetricsEntry.__table__.create(db.engine)
    #     db.create_all()
    app.run(debug=True)


