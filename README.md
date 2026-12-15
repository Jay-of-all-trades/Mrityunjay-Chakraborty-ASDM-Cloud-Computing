# Faculty Portal

Faculty Portal is a role-based web application for uploading, organising, searching, and downloading academic resources.

## Application Demo

[Watch the Faculty Portal video demo](https://drive.google.com/file/d/13iVPvnYVAZYFaD2G5J8p0rVi8qXDhRTS/view?usp=sharing)

## Features

- Separate student, faculty, and administrator sign-in flows
- Student self-registration
- Faculty and administrator resource uploads
- Resource search, category filtering, and pagination
- Download tracking and resource deletion controls
- Administrator account management and forced password changes
- Amazon S3 storage with local-disk storage for development
- AWS CloudWatch usage monitoring
- CSRF protection and secure HTTP-only sessions

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Flask |
| Database | SQLite for local development, PostgreSQL on AWS |
| Authentication | Flask-Login |
| Object storage | Amazon S3 |
| Monitoring | Amazon CloudWatch |
| Deployment | Gunicorn, AWS Elastic Beanstalk |
| Frontend | HTML, Jinja, CSS |

## Roles

| Role | Main permissions |
|---|---|
| Student | Register, view and search resources, download resources |
| Faculty | Student permissions plus upload and manage own resources |
| Administrator | Full access, user management, resource management, and usage reporting |

## Local Setup

### Prerequisites

- Python 3.12 or later
- pip

### Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
flask --app wsgi run --debug
```

Open `http://127.0.0.1:5000`.

By default, the application uses SQLite and local disk storage. Set `S3_BUCKET` to enable Amazon S3.

### Initial Administrator

For a new local database, the built-in administrator is created automatically:

- Email: `admin@portal.local`
- Password: `FacultyAdmin#2026`

The password must be changed at first sign-in. In deployed environments, configure `ADMIN_EMAIL` and `ADMIN_PASSWORD` before the first application start.

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Session and CSRF signing key | Development-only value |
| `DATABASE_URL` | SQLAlchemy database connection | SQLite `instance/fms.db` |
| `S3_BUCKET` | S3 resource bucket | Local disk |
| `AWS_REGION` | AWS region | `ap-south-1` in local config; production is `ap-southeast-2` |
| `CW_EC2_INSTANCE_ID` | EC2 instance ID for CPU metrics | Empty |
| `MAX_UPLOAD_MB` | Maximum upload size | `50` |
| `ALLOW_REGISTRATION` | Enable student registration | `1` |
| `ADMIN_EMAIL` | Initial administrator email | `admin@portal.local` |
| `ADMIN_PASSWORD` | Initial administrator password | Development default |
| `ADMIN_NAME` | Initial administrator name | `Administrator` |
| `TRUST_PROXY` | Enable trusted proxy handling | `0` |
| `SESSION_COOKIE_SECURE` | Require HTTPS session cookies | `0` |

## Production Deployment

The live application runs on AWS Elastic Beanstalk in `ap-southeast-2` (Sydney).

| Component | Live configuration |
|---|---|
| Elastic Beanstalk application | `college-portal` |
| Environment | `College-portal-env` (`e-vbyue25zns`), health green |
| Platform | Python 3.15 on Amazon Linux 2023 |
| Application version | `v1` |
| Public URL | [College-portal-env.eba-i222mtm9.ap-southeast-2.elasticbeanstalk.com](http://College-portal-env.eba-i222mtm9.ap-southeast-2.elasticbeanstalk.com) |
| Protocol | HTTP, port 80 |
| EC2 instance | `i-09e33711e02ed88da`, `t3.micro`, `ap-southeast-2a` |
| RDS database | `portal-db`, PostgreSQL 18.3, `db.t4g.micro`, single-AZ |
| RDS endpoint | `portal-db.cxg24us22q1m.ap-southeast-2.rds.amazonaws.com:5432` |
| File storage | S3 bucket `mycollege-faculty-files-2026` |
| Load balancer | None; single-instance environment |

### Architecture

```text
Internet (HTTP :80)
        |
        v
Elastic Beanstalk — WebServer / Standard
EC2 t3.micro — Python 3.15 / Amazon Linux 2023
Gunicorn + Flask application
     |                         |
     v                         v
Amazon RDS                Amazon S3
PostgreSQL 18.3           Faculty file uploads
db.t4g.micro
```

The environment uses VPC `vpc-0540d830b7f1da54b` and subnets `subnet-098c9d4b3a4be2458`, `subnet-04590871c2c478d53`, and `subnet-08e41ed7f1f26fee8`. The EC2 and RDS security groups are `sg-0c99819002a57ce03` and `sg-06167f7a4149756b1`, respectively. The reported public EC2 IP is `3.24.245.181`.

The application stores account and resource metadata in PostgreSQL and uploaded files in S3. AWS access is provided through the EC2 instance role; credentials are not embedded in the application source. The repository includes Elastic Beanstalk health-check and Nginx upload-size configuration.

## Docker

```bash
docker build -t faculty-portal .
docker run --rm -p 8000:8000 \
  -e SECRET_KEY="<secure-random-value>" \
  -e DATABASE_URL="<database-url>" \
  -e S3_BUCKET="<bucket-name>" \
  -e AWS_REGION="ap-southeast-2" \
  faculty-portal
```

Open `http://localhost:8000`.

The Docker setup is optional and is not the runtime configuration of the live Elastic Beanstalk environment.

## Main Application Routes

| Route | Purpose |
|---|---|
| `/` | Portal entry and sign-in redirect |
| `/health` | Deployment health check |
| `/dashboard` | Resource listing and search |
| `/upload` | Faculty and administrator uploads |
| `/register` | Student registration |
| `/admin/users` | User management |
| `/admin/usage` | Application and AWS usage reporting |

## Security Summary

- Passwords are stored as Werkzeug password hashes.
- CSRF protection is enabled.
- Session cookies are HTTP-only and use `SameSite=Lax`.
- Resource deletion and upload routes enforce role or ownership checks.
- Login return URLs are validated against open redirects.
- Uploaded filenames are sanitized.
- S3 objects use AES256 server-side encryption.
- S3 downloads use short-lived presigned URLs.

The current deployment is HTTP-only, single-instance, and uses a single-AZ database. It has no load balancer. HTTPS, a load balancer, and Multi-AZ database failover are not part of the current architecture.
