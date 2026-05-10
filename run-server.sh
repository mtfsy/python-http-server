docker run -it --rm -v "$(pwd)/":/app \
    -w /app \
    -p 8080:8080 \
    -e APP_NAME="$APP_NAME" \
    -e API_TOKEN="$API_TOKEN" \
    python:3.11-slim \
    python main.py 

