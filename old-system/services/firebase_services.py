import os.path as osp
import json
import pandas as pd
import tempfile
import firebase_admin
from firebase_admin import credentials
from firebase_admin import storage
from firebase_admin import firestore

from configs import FIREBASE_SERVICE_ACCOUNT_PATH, FIREBASE_PROJECT_ID

class FirebaseServices():
    def __init__(self, cred_path: str = FIREBASE_SERVICE_ACCOUNT_PATH, project_id: str = FIREBASE_PROJECT_ID):
        self.cred = credentials.Certificate(cred_path)
        self.app = firebase_admin.initialize_app(self.cred, {
            'storageBucket': f'{project_id}.appspot.com'
        })
        self.db = firestore.client()
    
    
    def save_df_to_storage(self, df: pd.DataFrame, storage_dir: str, filename: str):
        with tempfile.TemporaryDirectory() as tmpdirname:
            temp_file_path = osp.join(tmpdirname, f"{filename}.csv")
            # store to csv tempfile
            df.to_csv(temp_file_path, index=False)

            # upload to firebase storage
            storage_path = osp.join(storage_dir, f"{filename}.csv")        
        
            bucket = storage.bucket()
            blob = bucket.blob(storage_path)
            
            blob.upload_from_filename(temp_file_path)
    
    
    def save_json_to_firestore(self, collection_name:str, document_id, json_data: dict):
        doc_ref = self.db.collection(collection_name).document(document_id)
        
        # Set the json data
        doc_ref.set(json_data)
    
    
    def save_all_json_to_firestore(self, collection_name:str, json_data: list):
        for json_dict in json_data:
            doc_ref = self.db.collection(collection_name).document(json_dict["username"])
            
            # Set the json data
            doc_ref.set(json_dict)
    
    
    def load_json_from_firestore(self, collection_name:str, document_id):
        doc_ref = self.db.collection(collection_name).document(document_id)
        
        # Get the json data
        doc = doc_ref.get()
        return doc.to_dict()
    
    
    def load_all_json_from_firestore(self, collection_name:str):
        docs = self.db.collection(collection_name).stream()
        return [doc.to_dict() for doc in docs]
    
    
    def load_csv_from_storage(self, source_blob_name: str):
        bucket = storage.bucket()
        blob = bucket.blob(source_blob_name)
        
        # Download the csv file
        with tempfile.TemporaryDirectory() as tmpdirname:
            temp_file_path = osp.join(tmpdirname, f"data.csv")
            blob.download_to_filename(temp_file_path)
            df = pd.read_csv(temp_file_path)
            
            return df