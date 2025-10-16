FROM tiangolo/uwsgi-nginx-flask:python3.6
# Install dependencies: redis client, Flask-SQLAlchemy and SQLAlchemy compatible with Python 3.6
RUN pip install redis Flask-SQLAlchemy==2.4.4 SQLAlchemy==1.3.24
ADD /azure-vote /app
