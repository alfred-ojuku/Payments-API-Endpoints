#!/bin/bash

# Variables
PROJECT_ID="canopy-server"
SERVICE_NAME="hermes"
REGION="us-central1"
IMAGE_NAME="us-central1-docker.pkg.dev/$PROJECT_ID/mpesa-api/mpesa"

# Authenticate with GCP
echo "$GCP_SERVICE_KEY" > gcloud-key.json
gcloud auth activate-service-account --key-file=gcloud-key.json
gcloud auth configure-docker us-central1-docker.pkg.dev
gcloud config set project $PROJECT_ID

# Build and push Docker image
docker build -t $IMAGE_NAME:latest .
docker push $IMAGE_NAME:latest

# Deploy to Cloud Run
gcloud run deploy $SERVICE_NAME \
  --image $IMAGE_NAME:latest \
  --platform managed \
  --region $REGION \
  --allow-unauthenticated
