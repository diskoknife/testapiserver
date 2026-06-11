### What this is:
This is test task with creating web-server that proxying queries NEWS API (https://newsapi.org/). 
- Implemented layerly:
* Creating FastAPI application with mongoconnection
* Creating docker compose file unifying fastAPI*mongo in one project
* Creating k8s cluster for this
* Creating kustomize template with overlays
* Rotating database credential every 60s

## Stack:
- Python 3.14
- FastAPI (documentation - https://fastapi.tiangolo.com/) 0.136.3
- Mongo 8.0 (https://hub.docker.com/_/mongo) - choose appropriate image from here
- PyMongo async  - https://pymongo.readthedocs.io/en/stable/api/pymongo/asynchronous/index.html) - 4.17.0
- docker compose
- minikube

## FastAPI application implementation:
- application should use pymongo as connection driver to database
- server should have endpoints to make queries by GET query
- /health endpoint (will be used for k8s liveness probe)
- /ready endpoint (used for readiness check)
- /history - query to mongoDB with n latest queries&responses

## how to dockerize applications:
- Use non-root user and group
- Use python 3.14-slim image
- Use multi-stage build to crop size
- in docker-compose don't use versioning

## k8s instructions:
- create k8s secret for API KEY 
- create secret for database credentials. Mount it as file
- Create a cronjob that rotating secrets every 60s and triggers pod reconnection to database. 
- Install Ingress and configure communication between pods using appropriate services.
- Create resource limits and requests for every object. Requests and limits should be set in kustomize overlays

## Kustomize instructions:
- create 3 different clusters: dev, staging and production