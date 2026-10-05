# module/conspumtion.py
import random
def conspumtion(drivers):
        cons = [round(random.uniform(1, 10), 2) for _ in drivers]
        for driver, c in zip(drivers, cons):
            print(f"{driver}: {c} L/100km")
    