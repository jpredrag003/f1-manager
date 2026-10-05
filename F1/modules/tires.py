# modules/tires.py

def tire_simulation():
    a, b = 0, 1
    print("\nTire wear simulation:")
    while a < 100:
        print(f"Tire wear: {a}%")
        a, b = b, a + b

