#!/bin/bash
set -e

cd /app/backend

# Run database migrations
echo "Running database migrations..."
alembic upgrade head

# Start backend (bind to localhost only — proxied via frontend)
echo "Starting backend..."
uvicorn app.main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!

# Start frontend
echo "Starting frontend..."
cd /app/frontend
node server.js &
FRONTEND_PID=$!

# Graceful shutdown
trap 'echo "Shutting down..."; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; wait; exit 0' SIGTERM SIGINT

# Wait for either process to exit
wait -n $BACKEND_PID $FRONTEND_PID 2>/dev/null || true
EXIT_CODE=$?

# If one exits, kill the other
kill $BACKEND_PID $FRONTEND_PID 2>/dev/null || true
wait 2>/dev/null || true

exit $EXIT_CODE
