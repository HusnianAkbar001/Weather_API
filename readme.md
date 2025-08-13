# Weather Forecast API

FastAPI application for user authentication and weather forecasting with PostgreSQL database integration.

## Features

- User registration and authentication
- JWT token-based security
- PostgreSQL database integration
- 7-day weather forecast using Open-Meteo API
- Error handling and logging

## Project Structure

```
weather-api/
├── main.py              # Main FastAPI application
├── config.json          # Database and JWT configuration
├── .env                 # Environment variables
├── requirements.txt     # Python dependencies
└── README.md           # This file
```

## Installation & Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Database Setup

Create PostgreSQL database:
```sql
CREATE DATABASE Assesment_db;
```

### 3. Configuration

Update `config.json` with your database credentials:
```json
{
  "database": {
    "host": "localhost",
    "port": 5432,
    "user": "postgres",
    "password": "password",
    "name": "Assesment_db"
  },
  "jwt": {
    "secret_key": "your-super-secret-jwt-key",
    "algorithm": "HS256",
    "access_token_expire_hours": 24
  },
  "weather_api": {
    "default_lat": 33.6844,
    "default_lon": 73.0479
  }
}
```

### 4. Run the Application

```bash
python main.py
```

The API will be available at `http://localhost:8000`

## API Endpoints

### 1. User Signup

**Endpoint:** `POST /api/v1/auth/signup`

**CURL Command:**
```bash
curl --location 'http://localhost:8000/api/v1/auth/signup' \
--header 'Content-Type: application/json' \
--data-raw '{
  "email": "Husnain4@gmail.com",
  "password": "Admin@1234",
  "full_name": "Husnain Akbar Khan"
}
'
```

**Input:**
```json
{
  "email": "Husnain4@gmail.com",
  "password": "Admin@1234",
  "full_name": "Husnain Akbar Khan"
}
```

**Output:**
```json
{
    "message": "User created successfully",
    "user_id": 4,
    "email": "Husnain4@gmail.com"
}
```

### 2. User Login

**Endpoint:** `POST /api/v1/auth/login`

**CURL Command:**
```bash
curl --location 'http://localhost:8000/api/v1/auth/login' \
--header 'Content-Type: application/json' \
--data-raw '{
  "email": "Husnain4@gmail.com",
  "password": "Admin@1234"
}'
```

**Input:**
```json
{
  "email": "Husnain4@gmail.com",
  "password": "Admin@1234"
}
```

**Output:**
```json
{
    "access_token": "eyJhbGciOiJI...",
    "token_type": "bearer",
    "expires_in": 86400
}
```

### 3. Weather Forecast

**Endpoint:** `POST /api/v1/weather/forecast`

**CURL Command:**
```bash
curl --location 'http://localhost:8000/api/v1/weather/forecast' \
--header 'Content-Type: application/json' \
--header 'Authorization: Bearer eyJhbGciOiJIUz...' \
--data '{
  "date": "2025-08-13"
}'
```

**Headers Required:**
- `Authorization: Bearer <access_token>`

**Input:**
```json
{
  "date": "2025-08-13"
}
```

**Output:**
```json
{
    "location": "Lat: 33.6844, Lon: 73.0479",
    "forecast": [
        {
            "date": "2025-08-13",
            "temperature_max": 29.4,
            "temperature_min": 25.6,
            "description": "thunderstorm",
            "humidity": 88,
            "wind_speed": 13.1
        },
        {
            "date": "2025-08-14",
            "temperature_max": 26.9,
            "temperature_min": 25.1,
            "description": "thunderstorm",
            "humidity": 89,
            "wind_speed": 13.0
        },
        {
            "date": "2025-08-15",
            "temperature_max": 27.9,
            "temperature_min": 24.9,
            "description": "thunderstorm",
            "humidity": 90,
            "wind_speed": 11.6
        },
        {
            "date": "2025-08-16",
            "temperature_max": 32.5,
            "temperature_min": 24.3,
            "description": "fog",
            "humidity": 79,
            "wind_speed": 8.2
        },
        {
            "date": "2025-08-17",
            "temperature_max": 31.8,
            "temperature_min": 25.7,
            "description": "slight rain showers",
            "humidity": 83,
            "wind_speed": 9.0
        },
        {
            "date": "2025-08-18",
            "temperature_max": 29.0,
            "temperature_min": 25.1,
            "description": "thunderstorm",
            "humidity": 90,
            "wind_speed": 7.3
        },
        {
            "date": "2025-08-19",
            "temperature_max": 31.0,
            "temperature_min": 24.4,
            "description": "fog",
            "humidity": 86,
            "wind_speed": 9.4
        }
    ],
    "requested_date": "2025-08-13"
}
```


### 4. Get Current User Info

**Endpoint:** `GET /api/v1/auth/me`

**Headers Required:**
- `Authorization: Bearer <access_token>`

**Output:**
```json
{
    "id": 4,
    "email": "Husnain4@gmail.com",
    "full_name": "Husnain Akbar Khan",
    "is_active": true,
    "created_at": "2025-08-13T13:43:07.946977"
}
```

**CURL Command:**
```bash
curl --location 'http://localhost:8000/api/v1/auth/me' \
--header 'Authorization: Bearer <your_access_token>'
```

### 5. Health Check

**Endpoint:** `GET /health`

**Output:**
```json
{
    "status": "healthy",
    "timestamp": "2025-08-13T20:57:48.822324"
}
```

**CURL Command:**
```bash
curl --location 'http://localhost:8000/health'
```

## Authentication Flow

1. **Register** a new user using `/api/v1/auth/signup`
2. **Login** with credentials using `/api/v1/auth/login` to get access token
3. **Use the token** in Authorization header for protected endpoints

## Weather API

Uses Open-Meteo API to provide:
- 7-day weather forecast
- Temperature (max/min)
- Weather description
- Humidity percentage
- Wind speed

## Error Handling

The API provides detailed error responses:
- `400` - Bad Request (invalid data)
- `401` - Unauthorized (invalid/missing token)
- `409` - Conflict (email already exists)
- `500` - Internal Server Error
- `503` - Service Unavailable (weather API issues)


## Dependencies

All dependencies are listed in `requirements.txt`:
- FastAPI - Web framework
- asyncpg - PostgreSQL async driver
- passlib - Password hashing
- python-jose - JWT handling
- httpx - HTTP client for weather API
- pydantic - Data validation

## Security Features

- Password hashing using bcrypt
- JWT token authentication
- Input validation using Pydantic
- SQL injection protection with parameterized queries
- CORS protection ready