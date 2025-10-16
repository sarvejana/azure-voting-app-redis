from flask import Flask, request, render_template, abort
import os
import random
import redis
import socket
import sys

app = Flask(__name__)

# Load configurations from environment or config file
app.config.from_pyfile('config_file.cfg')

if ("VOTE1VALUE" in os.environ and os.environ['VOTE1VALUE']):
    button1 = os.environ['VOTE1VALUE']
else:
    button1 = app.config['VOTE1VALUE']

if ("VOTE2VALUE" in os.environ and os.environ['VOTE2VALUE']):
    button2 = os.environ['VOTE2VALUE']
else:
    button2 = app.config['VOTE2VALUE']

if ("TITLE" in os.environ and os.environ['TITLE']):
    title = os.environ['TITLE']
else:
    title = app.config['TITLE']

# Redis configurations
redis_server = os.environ['REDIS']

# Redis Connection
try:
    if "REDIS_PWD" in os.environ:
        r = redis.StrictRedis(host=redis_server,
                        port=6379,
                        password=os.environ['REDIS_PWD'])
    else:
        r = redis.Redis(redis_server)
    r.ping()
except redis.ConnectionError:
    exit('Failed to connect to Redis, terminating.')

# Change title to host name to demo NLB
if app.config['SHOWHOST'] == "true":
    title = socket.gethostname()

# Init Redis
if not r.get(button1): r.set(button1,0)
if not r.get(button2): r.set(button2,0)

@app.route('/', methods=['GET', 'POST'])
def index():

    if request.method == 'GET':

        # Get current values (single round-trip)
        vote1_bytes, vote2_bytes = r.mget([button1, button2])
        vote1 = vote1_bytes.decode('utf-8')
        vote2 = vote2_bytes.decode('utf-8')            

        # Return index with values
        return render_template("index.html", value1=int(vote1), value2=int(vote2), button1=button1, button2=button2, title=title)

    elif request.method == 'POST':

        vote = request.form.get('vote', '')

        if vote == 'reset':
            # Empty table and return results (use pipeline to minimize round-trips)
            pipeline = r.pipeline()
            pipeline.set(button1, 0)
            pipeline.set(button2, 0)
            pipeline.mget([button1, button2])
            _, _, values = pipeline.execute()
            vote1 = values[0].decode('utf-8')
            vote2 = values[1].decode('utf-8')
            return render_template("index.html", value1=int(vote1), value2=int(vote2), button1=button1, button2=button2, title=title)

        if vote not in (button1, button2):
            abort(400, description='Invalid vote option')

        # Insert vote result and fetch current values in a single pipeline
        pipeline = r.pipeline()
        pipeline.incr(vote, 1)
        pipeline.mget([button1, button2])
        _, values = pipeline.execute()
        vote1 = values[0].decode('utf-8')
        vote2 = values[1].decode('utf-8')

        # Return results
        return render_template("index.html", value1=int(vote1), value2=int(vote2), button1=button1, button2=button2, title=title)

if __name__ == "__main__":
    app.run()
