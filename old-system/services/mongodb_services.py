import os
from dotenv import load_dotenv
from bson import ObjectId

import pymongo

load_dotenv()
MONGO_CONNECTION_STRING = os.getenv("MONGO_CONNECTION_STRING")


class MongoDBService():
    def __init__(self):
        self.client = pymongo.MongoClient(MONGO_CONNECTION_STRING)
        
    
    def save_data(self, data: dict, database_name: str, collection_name: str, _id: str = None):
        # Select or Create a Database
        db = self.client[database_name]

        # Select or Create a Collection
        collection = db[collection_name]
        
        if _id is None:
            collection.insert_one(data)
        else:
            if isinstance(_id, str):
                _id = ObjectId(_id)
            collection.update_one({"_id": _id}, {"$set": data}, upsert=True)
        
        
    def load_data(self, database_name: str, collection_name: str, _id: str = None):
        # Select or Create a Database
        db = self.client[database_name]

        # Select or Create a Collection
        collection = db[collection_name]
        
        if _id is None:
            documents = [document for document in collection.find({})]
        else:
            if isinstance(_id, str):
                _id = ObjectId(_id)
            documents = [document for document in collection.find({"_id": _id})]
            
        return documents
        