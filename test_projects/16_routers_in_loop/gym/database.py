from pymongo import MongoClient

client = MongoClient("mongodb://mongo.test:27017", connect=False)
db = client["gym"]
