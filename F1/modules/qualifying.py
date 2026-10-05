# modules/qualifying.py

def analytics(track):
        while True:
            try:
                laps = int(input(f"How many laps does {track} have? "))
                lap_times = []

                for i in range(laps):
                    lap_time = float(input(f"Lap {i+1}: "))
                    lap_times.append(lap_time)

                    # Fastest lap
                    fastest_time = min(lap_times)
                    lap_number = lap_times.index(fastest_time) + 1  # +1 because laps start from 1
                    print(f"Fastest lap: {fastest_time} s in lap {lap_number}")

                    # Sorted list of all laps
                    lap_times_sorted = sorted(lap_times)

                    # Filtering laps under 70 s
                    filtered_laps = [lap for lap in lap_times if lap < 70]
                    filtered_laps.sort()

                print("All lap times sorted:", lap_times_sorted)
                print("Filtered lap times (<70s):", filtered_laps)
                break
            except ValueError:
                print("Please enter a number")
                return track
