from flask import Flask, render_template, request, jsonify, g
from pymongo import MongoClient
from contextlib import contextmanager
import pickle
import numpy as np
import os
from dotenv import load_dotenv
from datetime import datetime
from bson import json_util
import json

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'default_secret_key')

# Global MongoDB client (lazy initialization)
_client = None

# Load ML models
with open('iris_logistic_regression.pkl', 'rb') as f:
    logistic_model = pickle.load(f)

with open('iris_naive_bayes.pkl', 'rb') as f:
    naive_bayes_model = pickle.load(f)

with open('feature_names.pkl', 'rb') as f:
    feature_names = pickle.load(f)

with open('target_names.pkl', 'rb') as f:
    target_names = pickle.load(f)

def get_db():
    """Lazy MongoDB connection with DNS timeout fixes"""
    global _client
    if _client is None:
        uri = os.getenv('MONGO_URI')
        if not uri:
            raise ValueError("MONGO_URI not set in .env file")
        
        _client = MongoClient(
            uri,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=10000,
            socketTimeoutMS=20000,
            retryWrites=True,
            srvMaxHosts=1  # Helps with DNS issues
        )
        # Test connection
        _client.admin.command('ping')
        print("✅ MongoDB connected successfully!")
    
    return _client['fullstack_ai_lab']['predictions']

@app.teardown_appcontext
def close_db(error):
    """Close MongoDB connection"""
    global _client
    if _client:
        _client.close()
        _client = None

@app.route('/')
def home():
    return render_template('dashboard.html')

@app.route('/health')
def health():
    """Health check endpoint"""
    try:
        collection = get_db()
        return jsonify({'status': 'healthy', 'db': 'connected'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/predict', methods=['POST'])
def predict():
    try:
        data = request.get_json()
        features = data.get('features')
        model_name = data.get('model', 'logistic_regression')
        
        if not features or len(features) != 4:
            return jsonify({'error': 'Expected 4 features'}), 400
        
        features_array = np.array([features])
        
        # Select model
        if model_name == 'logistic_regression':
            model = logistic_model
        elif model_name == 'naive_bayes':
            model = naive_bayes_model
        else:
            return jsonify({'error': 'Invalid model name'}), 400
        
        # Predict
        prediction = model.predict(features_array)
        prediction_index = int(prediction[0])
        predicted_class = target_names[prediction_index]
        
        # Get probabilities
        probabilities = model.predict_proba(features_array)[0]
        prob_dict = {target_names[i]: float(probabilities[i]) for i in range(len(target_names))}
        
        # Store in database
        collection = get_db()
        prediction_record = {
            'timestamp': datetime.utcnow(),
            'model': model_name,
            'features': {feature_names[i]: features[i] for i in range(len(features))},
            'prediction': predicted_class,
            'prediction_index': prediction_index,
            'probabilities': prob_dict,
            'confidence': float(max(probabilities))
        }
        collection.insert_one(prediction_record)
        
        response = {
            'model_used': model_name,
            'prediction': predicted_class,
            'prediction_index': prediction_index,
            'probabilities': prob_dict,
            'confidence': float(max(probabilities))
        }
        return jsonify(response)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get prediction statistics for dashboard"""
    try:
        collection = get_db()
        
        # Total predictions
        total_predictions = predictions_collection.count_documents({})
        
        # Predictions by class
        pipeline = [{'$group': {'_id': '$prediction', 'count': {'$sum': 1}}}]
        predictions_by_class = list(collection.aggregate(pipeline))
        
        # Predictions by model
        pipeline = [{'$group': {'_id': '$model', 'count': {'$sum': 1}}}]
        predictions_by_model = list(collection.aggregate(pipeline))
        
        # Average confidence by model
        pipeline = [{'$group': {'_id': '$model', 'avg_confidence': {'$avg': '$confidence'}}}]
        avg_confidence_by_model = list(collection.aggregate(pipeline))
        
        # Recent predictions (last 10)
        recent_predictions = list(
            collection.find()
            .sort('timestamp', -1)
            .limit(10)
        )
        
        # Confidence distribution
        pipeline = [{
            '$group': {
                '_id': {
                    '$cond': [
                        {'$gte': ['$confidence', 0.9]}, 'High (>90%)',
                        {'$cond': [{'$gte': ['$confidence', 0.7]}, 'Medium (70-90%)', 'Low (<70%)']}
                    ]
                },
                'count': {'$sum': 1}
            }
        }]
        confidence_distribution = list(collection.aggregate(pipeline))
        
        return json.loads(json_util.dumps({
            'total_predictions': total_predictions,
            'predictions_by_class': predictions_by_class,
            'predictions_by_model': predictions_by_model,
            'avg_confidence_by_model': avg_confidence_by_model,
            'recent_predictions': recent_predictions,
            'confidence_distribution': confidence_distribution
        }))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/clear-history', methods=['POST'])
def clear_history():
    """Clear all prediction history"""
    try:
        collection = get_db()
        result = collection.delete_many({})
        return jsonify({
            'success': True,
            'deleted_count': result.deleted_count
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    print("🚀 Starting Flask AI Lab App...")
    print("📱 Dashboard: http://localhost:5000")
    print("🩺 Health check: http://localhost:5000/health")
    print("📊 API endpoints: /api/predict, /api/stats, /api/clear-history")
    app.run(debug=True, host='0.0.0.0', port=5000)
