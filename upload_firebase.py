import json
import firebase_admin
from firebase_admin import credentials, firestore

cred = credentials.Certificate("serviceAccountKey.json")
firebase_admin.initialize_app(cred)

db = firestore.client()

with open("firebase_data.json", "r", encoding="utf-8") as f:
    data = json.load(f)

for item in data:
    collection = item["model"].replace(".", "_")
    doc_id = str(item["pk"])

    db.collection(collection).document(doc_id).set(item["fields"])

print("Firebase upload successful!")