# backend/main.py
import os, uuid, mimetypes
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import boto3
from botocore.exceptions import BotoCoreError, ClientError

load_dotenv()
app = FastAPI()

# Allow your Next.js dev origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # add your prod domain later
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


AWS_REGION = os.getenv("AWS_REGION", "us-east-2")
S3_BUCKET = os.getenv("AWS_S3_BUCKET")

s3 = boto3.client("s3", region_name=AWS_REGION)

MAX_BYTES = 50 * 1024 * 1024  # 50 MB limit example

@app.post("/upload")
async def upload(file: UploadFile = File(...), request: Request = None):
    # Basic size guard (relies on client honoring Content-Length)
    size_hdr = request.headers.get("content-length")
    if size_hdr and int(size_hdr) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File too large")

    # Generate a safe key: keep extension, randomize name
    ext = os.path.splitext(file.filename)[1].lower()
    key = f"uploads/{uuid.uuid4().hex}{ext}"
    content_type = file.content_type or mimetypes.guess_type(file.filename)[0] or "application/octet-stream"

    try:
        # Stream directly; avoids reading full file in memory
        s3.upload_fileobj(
            Fileobj=file.file,
            Bucket=S3_BUCKET,
            Key=key,
            ExtraArgs={
                "ContentType": content_type,
                # "ServerSideEncryption": "AES256",  # optional; S3 now encrypts by default
                "ACL": "private",
            },
        )
    except (BotoCoreError, ClientError) as e:
        raise HTTPException(status_code=500, detail=f"Upload to S3 failed: {e}")
    finally:
        await file.close()


    return {"ok": True, "bucket": S3_BUCKET, "key": key, "contentType": content_type}
