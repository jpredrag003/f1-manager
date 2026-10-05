# modules/team.py

def manage_team(drivers):
        drivers[0] = input("First driver: ")
        drivers[1] = input("Second driver: ")
        drivers[2] = input("Test driver: ")
        print("\nCurrent drivers:", drivers)
        d4 = input("Add another test driver: ")
        drivers.append(d4)
        print("With additional test driver:", drivers)
        drivers = drivers[:2]  
        print("Without test drivers:", drivers)
        input("\nPress Enter to return to menu...")
        return drivers
