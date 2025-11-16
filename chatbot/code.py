from flask import Flask, request, jsonify
from flask_cors import CORS  # For cross-origin requests from front-end
import requests
import spacy
import sympy as sp
import redis  # For caching responses
import logging
import os
from dotenv import load_dotenv

load_dotenv()  # Load API keys from .env

app = Flask(__name__)
CORS(app)  # Enable CORS for web front-end

# Load NLP model
nlp = spacy.load("en_core_web_sm")

# Redis for caching (optional, for performance)
cache = redis.Redis(host='localhost', port=6379, db=0)

# Logging
logging.basicConfig(level=logging.INFO)

# API Config
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
GEMINI_URL = 'https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key=' + GEMINI_API_KEY  # Actual Gemini endpoint; adjust as per docs

@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.get_json()
        user_input = data.get('message', '').strip()
        session_id = data.get('session_id', 'default')  # For conversation history
        history = data.get('history', [])  # List of previous messages

        if not user_input:
            return jsonify({'response': 'Please provide a message!'}), 400

        # Step 1: NLP Processing for Intent and Entities
        doc = nlp(user_input.lower())
        intent = classify_intent(doc)
        entities = extract_entities(doc)

        if intent == 'calculation':
            solution = handle_calculation(user_input)
            if solution:
                return jsonify({'response': f"Calculation result: {solution}", 'intent': intent})

        cache_key = f"{session_id}:{user_input[:50]}"
        cached_response = cache.get(cache_key)
        if cached_response:
            return jsonify({'response': cached_response.decode('utf-8'), 'intent': intent})

        context = ' '.join(history[-5:])
        prompt = f"""
        You are a helpful AI assistant. Respond in clear, plain language to the user's query.
        Query: {user_input}
        Intent: {intent}
        Entities: {entities}
        Conversation Context: {context}
        Provide a solution that's accurate, step-by-step if needed, and context-aware. For troubleshooting, list steps. For recommendations, give options with reasons. Avoid jargon.
        """

        headers = {'Content-Type': 'application/json'}
        payload = {
            'contents': [{'parts': [{'text': prompt}]}],
            'generationConfig': {'temperature': 0.7, 'maxOutputTokens': 500}
        }
        response = requests.post(GEMINI_URL, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
        gemini_data = response.json()
        solution = gemini_data['candidates'][0]['content']['parts'][0]['text'].strip()

        solution = simplify_response(solution)

        cache.setex(cache_key, 3600, solution)
        logging.info(f"Query: {user_input} | Intent: {intent} | Response: {solution[:100]}...")

        return jsonify({'response': solution, 'intent': intent})

    except Exception:
        return jsonify({'response': 'Error occurred'}), 500

def classify_intent(doc):
    if any(token.lemma_ in ['calculate', 'solve', 'math']) or any(ent.label_ == 'CARDINAL' for ent in doc.ents):
        return 'calculation'
    elif any(token.lemma_ in ['fix', 'troubleshoot', 'problem']):
        return 'troubleshooting'
    elif any(token.lemma_ in ['recommend', 'suggest', 'best']):
        return 'recommendation'
    elif any(token.lemma_ in ['how', 'what', 'why']):
        return 'information'
    else:
        return 'advice'

def extract_entities(doc):
    return [ent.text for ent in doc.ents if ent.label_ in ['CARDINAL', 'ORG', 'PRODUCT']]

def handle_calculation(query):
    try:
        if 'solve' in query:
            expr = query.split('solve')[1].strip()
            x = sp.Symbol('x')
            eq = sp.Eq(sp.sympify(expr.split('=')[0]), sp.sympify(expr.split('=')[1]))
            solution = sp.solve(eq, x)
            return str(solution)
        else:
            return str(sp.sympify(query))
    except:
        return None

def simplify_response(response):
    replacements = {'algorithm': 'step-by-step method', 'quantum': 'advanced science'}
    for old, new in replacements.items():
        response = response.replace(old, new)
    return response

if __name__ == '__main__':
    app.run(debug=True)
