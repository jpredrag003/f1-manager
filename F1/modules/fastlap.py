# modules/fastlap.py
import random
def fastlap(drivers):
        laps = [random.randint(72, 100) for _ in range(len(drivers))]
        dr = dict(zip(drivers, laps))
        print("+"*50)
        print("Best laps: ")
        for k,v in dr.items():
            print(k,":" ,v,"s")
            return drivers
