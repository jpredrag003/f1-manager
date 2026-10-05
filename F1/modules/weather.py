# modules/weather.py

def tires(data):
    weather = input("What is the weather like? ").lower()

    if any(word in weather for word in data.get("rain", [])):
        print("Mount wet tires")
    elif any(word in weather for word in data.get("cloudy", [])):
        print("Mount medium tires")
    elif any(word in weather for word in data.get("sunny", [])):
        print("Mount soft tires")
    elif any(word in weather for word in data.get("cold", [])):
        print("Mount hard tires")
    elif any(word in weather for word in data.get("windy", [])):
        print("Monitor conditions – medium tires recommended")
    elif any(word in weather for word in data.get("foggy", [])):
        print("Low visibility – drive carefully, medium tires")
    else:
        print("Conditions unclear – stay on medium tires")

    input("\nPress Enter to return to menu...")
