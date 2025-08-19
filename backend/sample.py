
import os
from google.cloud import storage
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = "/home/mydeen0302/Projects/flask+react/gcp-json-468117-9cba7bee6726.json"

client = storage.Client()
bucket = client.bucket("dsstorage_1")

blobs = bucket.list_blobs()

for blob in blobs:
    print(f"gs://{bucket.name}/{blob.name}")
