# modules/race.py
def race(track):
    found = False  # Initialize the variable before reading the file
    try:
        with open("records.csv", "r") as rec:  # Open the file for reading
            for line in rec:
                fields = line.strip().split(',')  # Split the line into fields by comma
                if fields[0].lower() == track.lower():  # Case-insensitive comparison
                    print(f"Track: {fields[0]}\nGP: {fields[1]}\nTime: {fields[2]}\nDriver: {fields[3]}\nTeam: {fields[4]}\nYear: {fields[5]}\n")
                    found = True
                    break  # Break the loop after the first match

        if not found:
            print(f"Track '{track}' not found in records.csv")  # Updated file name

    except FileNotFoundError:
        print("File 'records.csv' not found.")
    except OSError as e:
        print(f"Error opening file: {e}")


    d = []  
    t = []  
    for i in range(5):
        d.append(input(f"Enter driver {i+1}: "))
        t.append(float(input(f'Enter time for driver {i+1}: ')))  
    race = {d[i]: t[i] for i in range(len(d))}  # Create a dictionary

    sorted_race = sorted(race.items(), key=lambda x: x[1])  # Sort by time
    
    # Print the race results
    print("\nRace results:")
    print(f"{'Position':<10} {'Driver':<20} {'Time':<10}")
    print("-" * 40)
    for i, (k, v) in enumerate(sorted_race, start=1):
        print(f"{i:<10} {k:<20} {v:10.3f}")

    # Formatting data for file writing
    results = "Race results:\n"
    results += f"{'Position':<10} {'Driver':<20} {'Time':<10}\n"
    results += "-" * 40 + "\n"
    for i, (k, v) in enumerate(sorted_race, start=1):
        results += f"{i:<10} {k:<20} {v:10.3f}\n"
    
    # Writing to file
    with open('results.txt', 'w', encoding='utf-8') as f:
        f.write(results)  # Write the formatted text to the file




