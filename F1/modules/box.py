# modules/box.py

def problem():
        while True:
            try:
                lap_time = float(input("Enter base lap time (s): "))
                box_lap = int(input("Which lap to go to BOX? "))
                for i in range(1, box_lap + 1):
                    s = lap_time - 0.5 * i  
                    print(f"Lap {i}: {s:.1f} s")      
                if i == box_lap:
                    print("BOX!")
                else:
                    print("Finished")
                    break

            except ValueError:
                print("Please enter a number")
