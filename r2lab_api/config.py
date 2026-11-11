from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql://root@localhost:5432/r2lab"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 10080  # 1 week
    jwt_audience: str = "r2lab.inria.fr"
    mail_mode: str = "smtp"  # "smtp" or "console"
    smtp_host: str = "localhost"
    smtp_port: int = 25
    mail_from: str = "noreply@r2lab.inria.fr"
    admin_email: str = "fit-r2lab-dev@inria.fr"
    base_url: str = "https://r2lab.inria.fr"
    # nodes are numbered 1..node_max (the slots of the testbed)
    node_max: int = 37

    model_config = {"env_prefix": "R2LAB_", "env_file": ".env"}


settings = Settings()
