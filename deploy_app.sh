#!/bin/bash

# Variables
PROJECT_ID="canopy-server"
SERVICE_NAME="hermes"
REGION="us-central1"
IMAGE_NAME="us-central1-docker.pkg.dev/$PROJECT_ID/mpesa-api/mpesa"

# Authenticate with GCP
gcloud auth configure-docker
gcloud auth activate-service-account --key-file=$GCP_SERVICE_KEY
gcloud config set project $PROJECT_ID

# Build and push Docker image
docker build submit -t us-central1-docker.pkg.dev/$PROJECT_ID/mpesa-api/mpesa:mpesapiatag

# Deploy to Cloud Run
gcloud run deploy $SERVICE_NAME \
  --image $IMAGE_NAME \
  --platform managed \
  --region $REGION \
  --allow-unauthenticated
