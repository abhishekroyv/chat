from flask import Flask, jsonify, request
from flask_cors import CORS
import os
<<<<<<< HEAD
=======
import socket
import mysql.connector

>>>>>>> a2cb859 (message up)

app = Flask(__name__)
CORS(app)

