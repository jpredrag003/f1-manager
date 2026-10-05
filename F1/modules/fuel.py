# modules/fuel.py

def fuel(track):
    while True:
        try:
            laps = int(input(f"How many laps does {track} have? "))
            fuel_per_lap = float(input("How much fuel does the car use per lap? "))
            capacity = float(input("What is the fuel tank capacity? "))
            reserve = float(input("What is the safety reserve (%): "))
            total_fuel = laps * fuel_per_lap * (1 + reserve / 100)

            remaining_fuel = capacity - total_fuel
            if remaining_fuel >= 0:
                print(f"Remaining fuel after {laps} laps: {remaining_fuel:.2f} kg")
            else:
                print(f"Warning: Not enough fuel. You need {abs(remaining_fuel):.2f} kg more fuel.")
            break  

        except ValueError:
            print("Please enter a valid number. Try again.")
    return track




