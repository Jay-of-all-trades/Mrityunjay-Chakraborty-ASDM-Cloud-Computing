# Faculty Portal - Technical Report

**Project:** Faculty Portal  
**Application name in AWS:** `college-portal`  
**Deployment region:** `ap-southeast-2`

**Demo video:** [Watch the Faculty Portal demo](https://drive.google.com/file/d/13iVPvnYVAZYFaD2G5J8p0rVi8qXDhRTS/view?usp=sharing)

## 1. Introduction

For this project, I developed a web portal for sharing academic resources. Students can register, search for resources, and download them. Faculty can upload and manage their own materials, while administrators can manage accounts and view usage information.

The application is built with Flask. It stores user and resource details in a database and stores uploaded files separately, either on local disk during development or in Amazon S3 in the deployed setup.

## 2. Main Features

- Separate sign-in pages for students, faculty, and administrators.
- Student self-registration.
- Faculty resource uploads, with a 50 MB maximum file size and allowed file-type checks.
- Resource search, category filtering, and paginated listings.
- Download counts and permission-controlled deletion.
- Administrator tools for managing and searching user accounts.
- Usage information for resources, downloads, users, and AWS storage.

## 3. Architecture

The live application is hosted in AWS Elastic Beanstalk. Requests reach the public environment over HTTP and are served by a Flask application running on an EC2 instance. The app uses RDS for PostgreSQL data and S3 for uploaded files.

![Faculty Portal AWS deployment architecture](docs/architecture.png)

The environment currently has one EC2 instance and no load balancer. The RDS database is single-AZ.

### Deployed AWS Environment

| Component | Details |
|---|---|
| Elastic Beanstalk app | `college-portal` |
| Environment | `College-portal-env` (`e-vbyue25zns`), health green |
| Region | `ap-southeast-2` |
| Platform and version | Python 3.15 on Amazon Linux 2023; application version `v1` |
| Public URL | [College-portal-env.eba-i222mtm9.ap-southeast-2.elasticbeanstalk.com](http://College-portal-env.eba-i222mtm9.ap-southeast-2.elasticbeanstalk.com) |
| EC2 | `i-09e33711e02ed88da`, `t3.micro`, `ap-southeast-2a` |
| RDS | `portal-db`, PostgreSQL 18.3, `db.t4g.micro`, single-AZ |
| RDS endpoint | `portal-db.cxg24us22q1m.ap-southeast-2.rds.amazonaws.com:5432` |
| S3 bucket | `mycollege-faculty-files-2026` |
| VPC | `vpc-0540d830b7f1da54b` |
| Subnets | `subnet-098c9d4b3a4be2458`, `subnet-04590871c2c478d53`, `subnet-08e41ed7f1f26fee8` |
| EC2 security group | `sg-0c99819002a57ce03` |
| RDS security group | `sg-06167f7a4149756b1` |
| Public EC2 IP | `3.24.245.181` |

The supplied deployment details list the S3 bucket region as `ap-southeast-2`.

## 4. Tools and Technologies

| Area | Technology |
|---|---|
| Web application | Python and Flask |
| Authentication | Flask-Login |
| Database access | Flask-SQLAlchemy |
| Form security | Flask-WTF CSRF protection |
| Local database | SQLite |
| Deployed database | PostgreSQL on Amazon RDS |
| File storage | Local disk or Amazon S3 |
| AWS integration | boto3 |
| Application server | Gunicorn |
| Hosting | AWS Elastic Beanstalk |

## 5. Data and User Roles

The application has two main database models:

- **User:** stores a user's name, email, password hash, role, department, account status, and login dates. Email addresses must be unique.
- **Resource:** stores the title, description, category, file details, storage key, download count, date added, and uploader.

The supported roles are `student`, `faculty`, and `admin`. Students can access resources. Faculty can also upload and manage their own resources. Administrators can manage users and resources.

## 6. Security

The application hashes passwords instead of storing them as plain text. CSRF protection is enabled, session cookies are HTTP-only, and role checks protect administrator and upload features. Faculty can delete their own uploads; administrators can delete any resource. Uploaded filenames are sanitized before use.

Files uploaded to S3 use AES256 server-side encryption. Downloads use presigned S3 links that expire after 60 seconds. AWS credentials are supplied through the EC2 instance role, not stored in the application source.

The current public endpoint uses HTTP. HTTPS is not configured in the described deployment.

## 7. Testing and Limitations

There is no automated test suite in the repository. The main areas to test are sign-in and registration, role permissions, password changes, uploads and downloads, resource search and deletion, database persistence, and AWS storage and monitoring.

Current limitations include:

- No password-reset or email-verification workflow.
- No automated tests included in the repository.
- No malware scanning for uploaded files.
- The deployed environment has one EC2 instance, no load balancer, and a single-AZ database.
- The current public endpoint uses HTTP rather than HTTPS.

## 8. Conclusion

This project provides a central place for students and faculty to share academic files, with administrator tools for account management and usage reporting. The live deployment uses Elastic Beanstalk, EC2, RDS PostgreSQL, and S3. The current setup meets the core application requirements, though HTTPS and higher-availability infrastructure are not configured.
