# modules/weatherType.py
import json

def readW():
    with open('weather.json') as file:
        try:
            data = json.load(file)
        except json.JSONDecodeError:
            print("Error loading JSON file!")
            exit()