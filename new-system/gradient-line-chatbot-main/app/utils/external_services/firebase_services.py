import os
import datetime

import firebase_admin
from firebase_admin import credentials, storage
from google.cloud import storage as gcs_storage

from app.config import Config


class FirebaseServices:
    def __init__(self):
        self.service_account_path = Config.FIREBASE_SERVICE_ACCOUNT_PATH
        self.bucket_name = "gradient-digital-group.firebasestorage.app"
        try:
            cred = credentials.Certificate(self.service_account_path)
            firebase_admin.initialize_app(cred, {"storageBucket": self.bucket_name})
        except:
            pass
        self.client = gcs_storage.Client.from_service_account_json(
            self.service_account_path
        )
        self.bucket = self.client.get_bucket(self.bucket_name)

    def get_url(self, destination):
        bucket = storage.bucket()
        blob = bucket.blob(destination)

        expiration_time = datetime.timedelta(days=7)  # URL expires in 7 days
        signed_url = blob.generate_signed_url(expiration=expiration_time)

        return signed_url

    def delete_file(self, file_name):
        """Deletes a file from Firebase Storage."""
        try:
            blob = self.bucket.blob(file_name)
            blob.delete()
            print(f"File {file_name} deleted successfully.")
        except Exception as e:
            print(f"An error occurred while trying to delete the file: {e}")
            raise

    def rename_file(self, old_file_path, new_file_path):
        if old_file_path == new_file_path:
            print("Old file path and new file path are the same.")
            return

        try:
            # Get the bucket
            bucket = self.bucket

            # Get the old blob
            old_blob = bucket.blob(old_file_path)

            # Copy the blob to the new location
            new_blob = bucket.copy_blob(old_blob, bucket, new_file_path)

            # Delete the old blob
            old_blob.delete()

            print(f"File renamed from {old_file_path} to {new_file_path}")
        except Exception as e:
            print(f"Error renaming file: {e}")

    def upload_file(self, source, destination):
        bucket = storage.bucket()
        blob = bucket.blob(destination)

        blob.upload_from_filename(source)

        expiration_time = datetime.timedelta(days=7)  # URL expires in 7 days
        signed_url = blob.generate_signed_url(expiration=expiration_time)

        return signed_url

    def upload_file_from_file(self, file_obj, destination):
        try:
            bucket = self.bucket
            blob = bucket.blob(destination)

            blob.upload_from_file(file_obj)

            expiration_time = datetime.timedelta(days=7)  # URL expires in 7 days
            signed_url = blob.generate_signed_url(expiration=expiration_time)

            return signed_url
        except Exception as e:
            print(f"Error uploading file from file object: {e}")
            return None

    def download_file(self, source_path, destination_path):
        try:
            os.makedirs(os.path.dirname(destination_path), exist_ok=True)
            bucket = self.bucket
            blob = bucket.blob(source_path)
            blob.download_to_filename(destination_path)
            print(f"File downloaded from {source_path} to {destination_path}")
        except Exception as e:
            print(f"Error downloading file: {e}")

    def upload_folder(self, local_folder, remote_folder):
        for root, _, files in os.walk(local_folder):
            for filename in files:
                local_path = os.path.join(root, filename)
                relative_path = os.path.relpath(local_path, local_folder)
                remote_path = os.path.join(remote_folder, relative_path).replace(
                    "\\", "/"
                )
                self.upload_file(local_path, remote_path)

    def download_folder(self, remote_folder, local_folder):
        blobs = self.bucket.list_blobs(prefix=remote_folder)
        for blob in blobs:
            if blob.name.endswith("/"):  # Skip "directory" markers
                continue
            relative_path = os.path.relpath(blob.name, remote_folder)
            local_path = os.path.join(local_folder, relative_path)
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            blob.download_to_filename(local_path)
            print(f"Downloaded {blob.name} → {local_path}")
