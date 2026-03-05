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

# Start TaskIQ worker for async tasks (memory writeback, image gen, backup)
echo "Starting TaskIQ worker..."
taskiq worker app.taskiq_broker:broker &
WORKER_PID=$!

# Start TaskIQ scheduler for cron tasks (moments/diary/backup)
echo "Starting TaskIQ scheduler..."
taskiq scheduler app.taskiq_scheduler:scheduler &
SCHEDULER_PID=$!

# Start frontend (internal port 3001, nginx fronts port 3000)
echo "Starting frontend..."
cd /app/frontend
HOSTNAME=127.0.0.1 PORT=3001 node server.js &
FRONTEND_PID=$!

# Start nginx (unified entry point on port 3000)
echo "Starting nginx..."
nginx &
NGINX_PID=$!

# Graceful shutdown
trap 'echo "Shutting down..."; kill $NGINX_PID $BACKEND_PID $WORKER_PID $SCHEDULER_PID $FRONTEND_PID 2>/dev/null; wait; exit 0' SIGTERM SIGINT

# Wait for either process to exit
wait -n $NGINX_PID $BACKEND_PID $WORKER_PID $SCHEDULER_PID $FRONTEND_PID 2>/dev/null || true
EXIT_CODE=$?

# If one exits, kill the others
kill $NGINX_PID $BACKEND_PID $WORKER_PID $SCHEDULER_PID $FRONTEND_PID 2>/dev/null || true
wait 2>/dev/null || true

exit $EXIT_CODE
