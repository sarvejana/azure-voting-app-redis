from flask import Flask, request, render_template, Blueprint, jsonify, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os
import random
import redis
import socket
import sys

app = Flask(__name__)

# Load configurations from environment or config file
app.config.from_pyfile('config_file.cfg')

# Database configuration for Logistics module (SQLite stored under /app)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:////app/logistics.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize ORM
db = SQLAlchemy(app)

# ---------------
# Logistics Models
# ---------------

class Vehicle(db.Model):
    __tablename__ = 'vehicles'
    id = db.Column(db.Integer, primary_key=True)
    registration_number = db.Column(db.String(64), unique=True, nullable=False)
    make = db.Column(db.String(64), nullable=False)
    model = db.Column(db.String(64), nullable=False)
    year = db.Column(db.Integer, nullable=True)
    capacity = db.Column(db.Integer, nullable=True)
    owner_name = db.Column(db.String(128), nullable=True)
    status = db.Column(db.String(32), nullable=True)  # e.g., Active, Inactive, Under Maintenance
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    insurance_policies = db.relationship('InsurancePolicy', backref='vehicle', lazy=True, cascade='all, delete-orphan')
    fitness_certificates = db.relationship('FitnessCertificate', backref='vehicle', lazy=True, cascade='all, delete-orphan')
    maintenance_records = db.relationship('MaintenanceRecord', backref='vehicle', lazy=True, cascade='all, delete-orphan')
    locations = db.relationship('VehicleLocation', backref='vehicle', lazy=True, cascade='all, delete-orphan')

    def as_dict(self):
        return {
            'id': self.id,
            'registration_number': self.registration_number,
            'make': self.make,
            'model': self.model,
            'year': self.year,
            'capacity': self.capacity,
            'owner_name': self.owner_name,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class InsurancePolicy(db.Model):
    __tablename__ = 'insurance_policies'
    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'), nullable=False)
    provider = db.Column(db.String(128), nullable=False)
    policy_number = db.Column(db.String(128), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    coverage_type = db.Column(db.String(64), nullable=True)
    premium_amount = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(32), nullable=True)  # e.g., Active, Expired

    def as_dict(self):
        return {
            'id': self.id,
            'vehicle_id': self.vehicle_id,
            'provider': self.provider,
            'policy_number': self.policy_number,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'coverage_type': self.coverage_type,
            'premium_amount': self.premium_amount,
            'status': self.status,
        }


class FitnessCertificate(db.Model):
    __tablename__ = 'fitness_certificates'
    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'), nullable=False)
    certificate_number = db.Column(db.String(128), nullable=False)
    valid_from = db.Column(db.Date, nullable=False)
    valid_to = db.Column(db.Date, nullable=False)
    inspected_on = db.Column(db.Date, nullable=True)

    def as_dict(self):
        return {
            'id': self.id,
            'vehicle_id': self.vehicle_id,
            'certificate_number': self.certificate_number,
            'valid_from': self.valid_from.isoformat() if self.valid_from else None,
            'valid_to': self.valid_to.isoformat() if self.valid_to else None,
            'inspected_on': self.inspected_on.isoformat() if self.inspected_on else None,
        }


class MaintenanceRecord(db.Model):
    __tablename__ = 'maintenance_records'
    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'), nullable=False)
    service_date = db.Column(db.Date, nullable=False)
    odometer_km = db.Column(db.Integer, nullable=True)
    description = db.Column(db.Text, nullable=True)
    cost = db.Column(db.Float, nullable=True)
    service_center = db.Column(db.String(128), nullable=True)

    def as_dict(self):
        return {
            'id': self.id,
            'vehicle_id': self.vehicle_id,
            'service_date': self.service_date.isoformat() if self.service_date else None,
            'odometer_km': self.odometer_km,
            'description': self.description,
            'cost': self.cost,
            'service_center': self.service_center,
        }


class VehicleLocation(db.Model):
    __tablename__ = 'vehicle_locations'
    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'), nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    speed_kmph = db.Column(db.Float, nullable=True)
    heading = db.Column(db.Float, nullable=True)

    def as_dict(self):
        return {
            'id': self.id,
            'vehicle_id': self.vehicle_id,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'speed_kmph': self.speed_kmph,
            'heading': self.heading,
        }


# ----------------
# Logistics Routes
# ----------------
logistics_bp = Blueprint('logistics', __name__, url_prefix='/logistics')


@logistics_bp.route('/', methods=['GET'])
def logistics_index():
    vehicles = Vehicle.query.order_by(Vehicle.created_at.desc()).all()
    return render_template('logistics_index.html', vehicles=vehicles, title='Logistics')


@logistics_bp.route('/vehicles/new', methods=['GET'])
def new_vehicle_form():
    return render_template('new_vehicle.html', title='Add Vehicle')


@logistics_bp.route('/vehicles/create', methods=['POST'])
def create_vehicle_form():
    registration_number = request.form.get('registration_number', '').strip()
    make = request.form.get('make', '').strip()
    model = request.form.get('model', '').strip()
    year = request.form.get('year', '').strip()
    capacity = request.form.get('capacity', '').strip()
    owner_name = request.form.get('owner_name', '').strip()
    status = request.form.get('status', '').strip() or 'Active'

    if not registration_number or not make or not model:
        return render_template('new_vehicle.html', error='Registration number, make and model are required.', title='Add Vehicle'), 400

    vehicle = Vehicle(
        registration_number=registration_number,
        make=make,
        model=model,
        year=int(year) if year else None,
        capacity=int(capacity) if capacity else None,
        owner_name=owner_name or None,
        status=status or None,
    )
    db.session.add(vehicle)
    db.session.commit()
    return redirect(url_for('logistics.vehicle_detail', vehicle_id=vehicle.id))


@logistics_bp.route('/vehicles/<int:vehicle_id>', methods=['GET'])
def vehicle_detail(vehicle_id: int):
    vehicle = Vehicle.query.get_or_404(vehicle_id)
    latest_location = VehicleLocation.query.filter_by(vehicle_id=vehicle.id).order_by(VehicleLocation.timestamp.desc()).first()
    insurance_policies = InsurancePolicy.query.filter_by(vehicle_id=vehicle.id).order_by(InsurancePolicy.end_date.desc()).all()
    fitness_list = FitnessCertificate.query.filter_by(vehicle_id=vehicle.id).order_by(FitnessCertificate.valid_to.desc()).all()
    maintenance_list = MaintenanceRecord.query.filter_by(vehicle_id=vehicle.id).order_by(MaintenanceRecord.service_date.desc()).all()
    return render_template(
        'vehicle_detail.html',
        vehicle=vehicle,
        latest_location=latest_location,
        insurance_policies=insurance_policies,
        fitness_list=fitness_list,
        maintenance_list=maintenance_list,
        title=f'Vehicle {vehicle.registration_number}'
    )


# ----- HTML form handlers -----

@logistics_bp.route('/vehicles/<int:vehicle_id>/locations/create', methods=['POST'])
def add_location_form(vehicle_id: int):
    vehicle = Vehicle.query.get_or_404(vehicle_id)
    latitude = float(request.form.get('latitude'))
    longitude = float(request.form.get('longitude'))
    speed_kmph = request.form.get('speed_kmph')
    heading = request.form.get('heading')
    loc = VehicleLocation(
        vehicle_id=vehicle.id,
        latitude=latitude,
        longitude=longitude,
        speed_kmph=float(speed_kmph) if speed_kmph else None,
        heading=float(heading) if heading else None,
    )
    db.session.add(loc)
    db.session.commit()
    return redirect(url_for('logistics.vehicle_detail', vehicle_id=vehicle.id))


@logistics_bp.route('/vehicles/<int:vehicle_id>/insurance/create', methods=['POST'])
def add_insurance_form(vehicle_id: int):
    vehicle = Vehicle.query.get_or_404(vehicle_id)
    provider = request.form.get('provider', '').strip()
    policy_number = request.form.get('policy_number', '').strip()
    start_date = request.form.get('start_date')
    end_date = request.form.get('end_date')
    coverage_type = request.form.get('coverage_type', '').strip() or None
    premium_amount = request.form.get('premium_amount')
    status_value = request.form.get('status', '').strip() or None
    policy = InsurancePolicy(
        vehicle_id=vehicle.id,
        provider=provider,
        policy_number=policy_number,
        start_date=datetime.strptime(start_date, '%Y-%m-%d').date() if start_date else None,
        end_date=datetime.strptime(end_date, '%Y-%m-%d').date() if end_date else None,
        coverage_type=coverage_type,
        premium_amount=float(premium_amount) if premium_amount else None,
        status=status_value,
    )
    db.session.add(policy)
    db.session.commit()
    return redirect(url_for('logistics.vehicle_detail', vehicle_id=vehicle.id))


@logistics_bp.route('/vehicles/<int:vehicle_id>/fitness/create', methods=['POST'])
def add_fitness_form(vehicle_id: int):
    vehicle = Vehicle.query.get_or_404(vehicle_id)
    certificate_number = request.form.get('certificate_number', '').strip()
    valid_from = request.form.get('valid_from')
    valid_to = request.form.get('valid_to')
    inspected_on = request.form.get('inspected_on')
    fitness = FitnessCertificate(
        vehicle_id=vehicle.id,
        certificate_number=certificate_number,
        valid_from=datetime.strptime(valid_from, '%Y-%m-%d').date() if valid_from else None,
        valid_to=datetime.strptime(valid_to, '%Y-%m-%d').date() if valid_to else None,
        inspected_on=datetime.strptime(inspected_on, '%Y-%m-%d').date() if inspected_on else None,
    )
    db.session.add(fitness)
    db.session.commit()
    return redirect(url_for('logistics.vehicle_detail', vehicle_id=vehicle.id))


@logistics_bp.route('/vehicles/<int:vehicle_id>/maintenance/create', methods=['POST'])
def add_maintenance_form(vehicle_id: int):
    vehicle = Vehicle.query.get_or_404(vehicle_id)
    service_date = request.form.get('service_date')
    odometer_km = request.form.get('odometer_km')
    description = request.form.get('description', '').strip() or None
    cost = request.form.get('cost')
    service_center = request.form.get('service_center', '').strip() or None
    record = MaintenanceRecord(
        vehicle_id=vehicle.id,
        service_date=datetime.strptime(service_date, '%Y-%m-%d').date() if service_date else None,
        odometer_km=int(odometer_km) if odometer_km else None,
        description=description,
        cost=float(cost) if cost else None,
        service_center=service_center,
    )
    db.session.add(record)
    db.session.commit()
    return redirect(url_for('logistics.vehicle_detail', vehicle_id=vehicle.id))


# ----- REST API -----

@logistics_bp.route('/api/vehicles', methods=['GET'])
def api_list_vehicles():
    vehicles = Vehicle.query.order_by(Vehicle.created_at.desc()).all()
    return jsonify([v.as_dict() for v in vehicles])


@logistics_bp.route('/api/vehicles', methods=['POST'])
def api_create_vehicle():
    data = request.get_json(silent=True) or {}
    required = ['registration_number', 'make', 'model']
    for key in required:
        if not data.get(key):
            return jsonify({'error': f'Missing required field: {key}'}), 400

    vehicle = Vehicle(
        registration_number=data['registration_number'].strip(),
        make=data['make'].strip(),
        model=data['model'].strip(),
        year=int(data['year']) if data.get('year') else None,
        capacity=int(data['capacity']) if data.get('capacity') else None,
        owner_name=(data.get('owner_name') or '').strip() or None,
        status=(data.get('status') or '').strip() or 'Active',
    )
    db.session.add(vehicle)
    db.session.commit()
    return jsonify(vehicle.as_dict()), 201


@logistics_bp.route('/api/vehicles/<int:vehicle_id>', methods=['GET'])
def api_get_vehicle(vehicle_id: int):
    vehicle = Vehicle.query.get_or_404(vehicle_id)
    return jsonify(vehicle.as_dict())


@logistics_bp.route('/api/vehicles/<int:vehicle_id>', methods=['PUT'])
def api_update_vehicle(vehicle_id: int):
    vehicle = Vehicle.query.get_or_404(vehicle_id)
    data = request.get_json(silent=True) or {}
    for field in ['registration_number', 'make', 'model', 'owner_name', 'status']:
        if field in data and data[field] is not None:
            setattr(vehicle, field, data[field])
    if 'year' in data and data['year'] is not None:
        vehicle.year = int(data['year'])
    if 'capacity' in data and data['capacity'] is not None:
        vehicle.capacity = int(data['capacity'])
    db.session.commit()
    return jsonify(vehicle.as_dict())


@logistics_bp.route('/api/vehicles/<int:vehicle_id>/locations', methods=['POST'])
def api_add_location(vehicle_id: int):
    Vehicle.query.get_or_404(vehicle_id)
    data = request.get_json(silent=True) or {}
    try:
        latitude = float(data['latitude'])
        longitude = float(data['longitude'])
    except (KeyError, ValueError):
        return jsonify({'error': 'latitude and longitude are required and must be numbers'}), 400
    speed_kmph = float(data['speed_kmph']) if data.get('speed_kmph') is not None else None
    heading = float(data['heading']) if data.get('heading') is not None else None
    loc = VehicleLocation(
        vehicle_id=vehicle_id,
        latitude=latitude,
        longitude=longitude,
        speed_kmph=speed_kmph,
        heading=heading,
    )
    db.session.add(loc)
    db.session.commit()
    return jsonify(loc.as_dict()), 201


@logistics_bp.route('/api/vehicles/<int:vehicle_id>/locations/latest', methods=['GET'])
def api_latest_location(vehicle_id: int):
    Vehicle.query.get_or_404(vehicle_id)
    latest = VehicleLocation.query.filter_by(vehicle_id=vehicle_id).order_by(VehicleLocation.timestamp.desc()).first()
    if not latest:
        return jsonify({}), 204
    return jsonify(latest.as_dict())


@logistics_bp.route('/api/vehicles/<int:vehicle_id>/insurance', methods=['GET', 'POST'])
def api_insurance(vehicle_id: int):
    Vehicle.query.get_or_404(vehicle_id)
    if request.method == 'GET':
        policies = InsurancePolicy.query.filter_by(vehicle_id=vehicle_id).order_by(InsurancePolicy.end_date.desc()).all()
        return jsonify([p.as_dict() for p in policies])
    data = request.get_json(silent=True) or {}
    try:
        start_date = datetime.strptime(data.get('start_date'), '%Y-%m-%d').date() if data.get('start_date') else None
        end_date = datetime.strptime(data.get('end_date'), '%Y-%m-%d').date() if data.get('end_date') else None
    except ValueError:
        return jsonify({'error': 'Dates must be in YYYY-MM-DD format'}), 400
    policy = InsurancePolicy(
        vehicle_id=vehicle_id,
        provider=(data.get('provider') or '').strip(),
        policy_number=(data.get('policy_number') or '').strip(),
        start_date=start_date,
        end_date=end_date,
        coverage_type=(data.get('coverage_type') or '').strip() or None,
        premium_amount=float(data['premium_amount']) if data.get('premium_amount') is not None else None,
        status=(data.get('status') or '').strip() or None,
    )
    db.session.add(policy)
    db.session.commit()
    return jsonify(policy.as_dict()), 201


@logistics_bp.route('/api/vehicles/<int:vehicle_id>/fitness', methods=['GET', 'POST'])
def api_fitness(vehicle_id: int):
    Vehicle.query.get_or_404(vehicle_id)
    if request.method == 'GET':
        items = FitnessCertificate.query.filter_by(vehicle_id=vehicle_id).order_by(FitnessCertificate.valid_to.desc()).all()
        return jsonify([i.as_dict() for i in items])
    data = request.get_json(silent=True) or {}
    try:
        valid_from = datetime.strptime(data.get('valid_from'), '%Y-%m-%d').date() if data.get('valid_from') else None
        valid_to = datetime.strptime(data.get('valid_to'), '%Y-%m-%d').date() if data.get('valid_to') else None
        inspected_on = datetime.strptime(data.get('inspected_on'), '%Y-%m-%d').date() if data.get('inspected_on') else None
    except ValueError:
        return jsonify({'error': 'Dates must be in YYYY-MM-DD format'}), 400
    item = FitnessCertificate(
        vehicle_id=vehicle_id,
        certificate_number=(data.get('certificate_number') or '').strip(),
        valid_from=valid_from,
        valid_to=valid_to,
        inspected_on=inspected_on,
    )
    db.session.add(item)
    db.session.commit()
    return jsonify(item.as_dict()), 201


@logistics_bp.route('/api/vehicles/<int:vehicle_id>/maintenance', methods=['GET', 'POST'])
def api_maintenance(vehicle_id: int):
    Vehicle.query.get_or_404(vehicle_id)
    if request.method == 'GET':
        items = MaintenanceRecord.query.filter_by(vehicle_id=vehicle_id).order_by(MaintenanceRecord.service_date.desc()).all()
        return jsonify([i.as_dict() for i in items])
    data = request.get_json(silent=True) or {}
    try:
        service_date = datetime.strptime(data.get('service_date'), '%Y-%m-%d').date() if data.get('service_date') else None
    except ValueError:
        return jsonify({'error': 'Dates must be in YYYY-MM-DD format'}), 400
    item = MaintenanceRecord(
        vehicle_id=vehicle_id,
        service_date=service_date,
        odometer_km=int(data['odometer_km']) if data.get('odometer_km') is not None else None,
        description=(data.get('description') or '').strip() or None,
        cost=float(data['cost']) if data.get('cost') is not None else None,
        service_center=(data.get('service_center') or '').strip() or None,
    )
    db.session.add(item)
    db.session.commit()
    return jsonify(item.as_dict()), 201


# Register blueprint and ensure tables exist
app.register_blueprint(logistics_bp)

with app.app_context():
    db.create_all()

if ("VOTE1VALUE" in os.environ and os.environ['VOTE1VALUE']):
    button1 = os.environ['VOTE1VALUE']
else:
    button1 = app.config['VOTE1VALUE']

if ("VOTE2VALUE" in os.environ and os.environ['VOTE2VALUE']):
    button2 = os.environ['VOTE2VALUE']
else:
    button2 = app.config['VOTE2VALUE']

if ("TITLE" in os.environ and os.environ['TITLE']):
    title = os.environ['TITLE']
else:
    title = app.config['TITLE']

# Redis configurations
redis_server = os.environ['REDIS']

# Redis Connection
try:
    if "REDIS_PWD" in os.environ:
        r = redis.StrictRedis(host=redis_server,
                        port=6379,
                        password=os.environ['REDIS_PWD'])
    else:
        r = redis.Redis(redis_server)
    r.ping()
except redis.ConnectionError:
    exit('Failed to connect to Redis, terminating.')

# Change title to host name to demo NLB
if app.config['SHOWHOST'] == "true":
    title = socket.gethostname()

# Init Redis
if not r.get(button1): r.set(button1,0)
if not r.get(button2): r.set(button2,0)

@app.route('/', methods=['GET', 'POST'])
def index():

    if request.method == 'GET':

        # Get current values
        vote1 = r.get(button1).decode('utf-8')
        vote2 = r.get(button2).decode('utf-8')            

        # Return index with values
        return render_template("index.html", value1=int(vote1), value2=int(vote2), button1=button1, button2=button2, title=title)

    elif request.method == 'POST':

        if request.form['vote'] == 'reset':
            
            # Empty table and return results
            r.set(button1,0)
            r.set(button2,0)
            vote1 = r.get(button1).decode('utf-8')
            vote2 = r.get(button2).decode('utf-8')
            return render_template("index.html", value1=int(vote1), value2=int(vote2), button1=button1, button2=button2, title=title)
        
        else:

            # Insert vote result into DB
            vote = request.form['vote']
            r.incr(vote,1)
            
            # Get current values
            vote1 = r.get(button1).decode('utf-8')
            vote2 = r.get(button2).decode('utf-8')  
                
            # Return results
            return render_template("index.html", value1=int(vote1), value2=int(vote2), button1=button1, button2=button2, title=title)

if __name__ == "__main__":
    app.run()
