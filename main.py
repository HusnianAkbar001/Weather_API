from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from passlib.context import CryptContext
from jose import JWTError, jwt
from datetime import datetime, timedelta, date
import asyncpg
import json
import httpx
import logging
from typing import Optional, List
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, date

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Load configuration
def load_config():
    try:
        with open("config.json", "r") as f:
            return json.load(f)
    except FileNotFoundError:
        logger.error("config.json file not found")
        raise HTTPException(status_code=500, detail="Configuration file not found")
    except json.JSONDecodeError:
        logger.error("Invalid JSON in config.json")
        raise HTTPException(status_code=500, detail="Invalid configuration file")


config = load_config()

# Security configuration
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# Database connection pool
db_pool = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    global db_pool
    try:
        db_pool = await asyncpg.create_pool(
            host=config["database"]["host"],
            port=config["database"]["port"],
            user=config["database"]["user"],
            password=config["database"]["password"],
            database=config["database"]["name"],
            min_size=5,
            max_size=20,
        )
        logger.info("Database connection pool created successfully")

        # Create users table if not exists
        async with db_pool.acquire() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    email VARCHAR(255) UNIQUE NOT NULL,
                    hashed_password VARCHAR(255) NOT NULL,
                    full_name VARCHAR(255),
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """
            )
            logger.info("Users table created/verified successfully")

    except Exception as e:
        logger.error(f"Failed to initialize database: {str(e)}")
        raise

    yield

    # Shutdown
    if db_pool:
        await db_pool.close()
        logger.info("Database connection pool closed")


# Initialize FastAPI app
app = FastAPI(
    title="Weather Forecast API",
    description="A production-ready API for user authentication and weather forecasting",
    version="1.0.0",
    lifespan=lifespan,
)


# Pydantic models
class UserSignup(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "password": "password123",
                "full_name": "Husnain",
            }
        }


class UserLogin(BaseModel):
    email: EmailStr
    password: str

    class Config:
        json_schema_extra = {
            "example": {"email": "user@example.com", "password": "password123"}
        }


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: Optional[str]
    is_active: bool
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str
    expires_in: int


class WeatherRequest(BaseModel):
    date: date

    class Config:
        json_schema_extra = {"example": {"date": "2025-08-13"}}


class WeatherData(BaseModel):
    date: str
    temperature_max: float
    temperature_min: float
    description: str
    humidity: int
    wind_speed: float


class WeatherResponse(BaseModel):
    location: str
    forecast: List[WeatherData]
    requested_date: str


# Utility functions
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=24)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, config["jwt"]["secret_key"], algorithm=config["jwt"]["algorithm"]
    )
    return encoded_jwt


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            credentials.credentials,
            config["jwt"]["secret_key"],
            algorithms=[config["jwt"]["algorithm"]],
        )
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    async with db_pool.acquire() as conn:
        user = await conn.fetchrow("SELECT * FROM users WHERE email = $1", email)
        if user is None:
            raise credentials_exception
        return dict(user)


# API Routes
@app.post(
    "/api/v1/auth/signup", response_model=dict, status_code=status.HTTP_201_CREATED
)
async def signup(user: UserSignup):
    """
    Register a new user account
    """
    try:
        async with db_pool.acquire() as conn:
            # Check if user already exists
            existing_user = await conn.fetchrow(
                "SELECT id FROM users WHERE email = $1", user.email
            )
            if existing_user:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email already registered",
                )

            # Hash password and create user
            hashed_password = get_password_hash(user.password)
            user_id = await conn.fetchval(
                """INSERT INTO users (email, hashed_password, full_name) 
                   VALUES ($1, $2, $3) RETURNING id""",
                user.email,
                hashed_password,
                user.full_name,
            )

            logger.info(f"New user created with ID: {user_id}")
            return {
                "message": "User created successfully",
                "user_id": user_id,
                "email": user.email,
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error during signup: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )


@app.post("/api/v1/auth/login", response_model=Token)
async def login(user_credentials: UserLogin):
    """
    Authenticate user and return JWT token
    """
    try:
        async with db_pool.acquire() as conn:
            user = await conn.fetchrow(
                "SELECT * FROM users WHERE email = $1", user_credentials.email
            )

            if not user or not verify_password(
                user_credentials.password, user["hashed_password"]
            ):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Incorrect email or password",
                    headers={"WWW-Authenticate": "Bearer"},
                )

            if not user["is_active"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Inactive user account",
                )

            access_token_expires = timedelta(
                hours=config["jwt"]["access_token_expire_hours"]
            )
            access_token = create_access_token(
                data={"sub": user["email"]}, expires_delta=access_token_expires
            )

            logger.info(f"User {user['email']} logged in successfully")
            return {
                "access_token": access_token,
                "token_type": "bearer",
                "expires_in": config["jwt"]["access_token_expire_hours"] * 3600,
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error during login: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )


@app.post("/api/v1/weather/forecast", response_model=WeatherResponse)
async def get_weather_forecast(
    weather_request: WeatherRequest, current_user: dict = Depends(get_current_user)
):
    """
    Get 7-day weather forecast starting from the specified date
    """
    try:
        # Using Open-Meteo API
        base_url = "https://api.open-meteo.com/v1/forecast"

        # Default location (can be made configurable)
        lat = config["weather_api"]["default_lat"]
        lon = config["weather_api"]["default_lon"]
        start_date = weather_request.date
        end_date = weather_request.date + timedelta(days=6)
        
        params = {
            "latitude": lat,
            "longitude": lon,
            "start_date": start_date.strftime("%Y-%m-%d"),
            "end_date": end_date.strftime("%Y-%m-%d"),
            "daily": "temperature_2m_max,temperature_2m_min,weather_code,relative_humidity_2m_mean,wind_speed_10m_max",
            "timezone": "auto",
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            logger.info(f"Making weather API request: {base_url} with params: {params}")
            response = await client.get(base_url, params=params)
            response.raise_for_status()
            weather_data = response.json()
            logger.info(
                f"Weather API response received: {len(str(weather_data))} characters"
            )

        # Weather code to description mapping
        weather_codes = {
            0: "Clear sky",
            1: "Mainly clear",
            2: "Partly cloudy",
            3: "Overcast",
            45: "Fog",
            48: "Depositing rime fog",
            51: "Light drizzle",
            53: "Moderate drizzle",
            55: "Dense drizzle",
            56: "Light freezing drizzle",
            57: "Dense freezing drizzle",
            61: "Slight rain",
            63: "Moderate rain",
            65: "Heavy rain",
            66: "Light freezing rain",
            67: "Heavy freezing rain",
            71: "Slight snow",
            73: "Moderate snow",
            75: "Heavy snow",
            77: "Snow grains",
            80: "Slight rain showers",
            81: "Moderate rain showers",
            82: "Violent rain showers",
            85: "Slight snow showers",
            86: "Heavy snow showers",
            95: "Thunderstorm",
            96: "Thunderstorm with slight hail",
            99: "Thunderstorm with heavy hail",
        }

        # Process weather data with better error handling
        forecast_list = []

        if "daily" not in weather_data:
            logger.error(f"Missing 'daily' key in weather response: {weather_data}")
            raise HTTPException(status_code=503, detail="Invalid weather data format")

        daily_data = weather_data["daily"]

        for i in range(min(7, len(daily_data["time"]))):  # Limit to 7 days
            weather_code = (
                daily_data.get("weather_code", [0] * 7)[i]
                if i < len(daily_data.get("weather_code", []))
                else 0
            )
            description = weather_codes.get(weather_code, "Clear sky")

            forecast_list.append(
                WeatherData(
                    date=daily_data["time"][i],
                    temperature_max=round(
                        (
                            daily_data["temperature_2m_max"][i]
                            if daily_data["temperature_2m_max"][i]
                            else 25.0
                        ),
                        1,
                    ),
                    temperature_min=round(
                        (
                            daily_data["temperature_2m_min"][i]
                            if daily_data["temperature_2m_min"][i]
                            else 15.0
                        ),
                        1,
                    ),
                    description=description.lower(),
                    humidity=round(
                        daily_data["relative_humidity_2m_mean"][i]
                        if daily_data["relative_humidity_2m_mean"][i]
                        else 60
                    ),
                    wind_speed=round(
                        (
                            daily_data["wind_speed_10m_max"][i]
                            if daily_data["wind_speed_10m_max"][i]
                            else 5.0
                        ),
                        1,
                    ),
                )
            )

        logger.info(f"Weather forecast retrieved for user {current_user['email']}")
        return WeatherResponse(
            location=f"Lat: {lat}, Lon: {lon}",
            forecast=forecast_list,
            requested_date=weather_request.date.strftime("%Y-%m-%d"),
        )

    except httpx.HTTPStatusError as e:
        logger.error(
            f"Weather API HTTP error: {e.response.status_code} - {e.response.text}"
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Weather service error: {e.response.status_code}",
        )
    except httpx.TimeoutException:
        logger.error("Weather API timeout")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Weather service timeout",
        )
    except KeyError as e:
        logger.error(f"Missing key in weather data: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Weather data format error: missing {str(e)}",
        )
    except Exception as e:
        logger.error(f"Error fetching weather forecast: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Weather service error: {str(e)}",
        )


@app.get("/api/v1/auth/me", response_model=UserResponse)
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    """
    Get current user information
    """
    return UserResponse(**current_user)


@app.get("/health")
async def health_check():
    """
    Health check endpoint
    """
    return {"status": "healthy", "timestamp": datetime.utcnow()}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
