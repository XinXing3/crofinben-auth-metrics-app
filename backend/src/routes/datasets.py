from flask import Blueprint, request, jsonify, session
from extensions import db
from models.dataset import Dataset
from models.language import Language # Import Language model
from services.import_service import ImportService # Import ImportService for _get_or_create_language
from routes.auth import login_required
from sqlalchemy.exc import IntegrityError

datasets_bp = Blueprint('datasets', __name__)

@datasets_bp.route('/', methods=['POST'])
@login_required
def create_dataset():
    data = request.get_json()
    dataset_name = data.get('dataset_name')
    language_name = data.get('language_name', 'Unknown') # New: get language_name

    if not dataset_name:
        return jsonify({'message': 'Dataset name is required.'}), 400

    # New: Get or create language object
    language_obj = ImportService._get_or_create_language(language_name)
    if not language_obj:
        return jsonify({'message': f'Invalid language name: {language_name}'}), 400

    existing_dataset = Dataset.query.filter_by(dataset_name=dataset_name).first()
    if existing_dataset:
        return jsonify({'message': 'Dataset with this name already exists.'}), 409

    new_dataset = Dataset(dataset_name=dataset_name, dataset_language_id=language_obj.id) # New: link language

    try:
        db.session.add(new_dataset)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({'message': 'Failed to create dataset due to a database error.'}), 500

    return jsonify({
        'message': 'Dataset created successfully.',
        'dataset': {
            'id': new_dataset.id,
            'dataset_name': new_dataset.dataset_name,
            'dataset_language_id': new_dataset.dataset_language_id, # Include language_id in response
        }
    }), 201

@datasets_bp.route('/', methods=['GET'])
@login_required
def get_all_datasets():
    datasets = Dataset.query.order_by(Dataset.dataset_name.asc()).all()
    return jsonify([
        {
            'id': ds.id,
            'dataset_name': ds.dataset_name,
        } for ds in datasets
    ]), 200

@datasets_bp.route('/languages', methods=['GET'])
@login_required
def get_all_languages():
    languages = Language.query.order_by(Language.language_name.asc()).all()
    return jsonify([
        {
            'id': lang.id,
            'language_name': lang.language_name,
        } for lang in languages
    ]), 200
