import random
import json
from modules.tires import tire_simulation
from modules.weather import tires
from modules.box import problem
from modules.engine import mode
from modules.bolide import bolide
from modules.team import manage_team
from modules.fuel import fuel
from modules.fastlap import fastlap
from modules.race import race
from modules.concurention import analytics as concur_analytics
from modules.qualifying import analytics as qual_analytics
from modules.conspumtion import conspumtion


with open('weather.json') as file:
    try:
        data = json.load(file)
    except json.JSONDecodeError:
        print("Greška u učitavanju JSON fajla!")
        exit()

drivers = ["Driver 1", "Driver 2", "Test Driver"]
track = input("Enter track name: ")
country = input("Which country is it in: ")


while True:
    print("\n" + "#" * 20)
    print(f"{country.upper()} GP - {track.upper()}")
    print("#" * 20)

    print("1. Your team")
    print("2. Fuel")
    print("3. Tires")
    print("4. Weather")   
    print("5. Bolide problems") 
    print("6. Engine optimization") 
    print("7. Qualifying analytics") 
    print("8. Fuel consumption") 
    print("9. Bolide Evidentiion") 
    print("10. Concurention analytics") 
    print("11. Driver analytics") 
    print("12. Race simulation")
    print("0. Exit")

    choice = input("Choose an option: ")

    # ===== TEAM =====
    if choice == "1":
        drivers = manage_team(drivers)
        input("\nPress Enter to return to menu...")

    # ===== FUEL =====
    elif choice == "2":
        fuel(track)
        input("\nPress Enter to return to menu...")

    # ===== TIRES =====
    elif choice == "3":
        tire_simulation()
        input("\nPress Enter to return to menu...")

    # ===== WEATHER =====
    elif choice == "4":
        tires(data)
        input("\nPress Enter to return to menu...")


    # ===== BOLIDE PROBLEMS =====
    elif choice == "5":
        problem()
        input("\nPress Enter to return to menu...")


    # ===== ENGINE OPTIMIZATION =====
    elif choice == "6":
        mode()
        input("\nPress Enter to return to menu...")


    # ===== QUALIFYING ANALYTICS=====
    elif choice == "7":
        qual_analytics(track)
        input("\nPress Enter to return to menu...")


    # ===== FUEL CONSUMPTION=====
    elif choice == "8":
        conspumtion(drivers)
        input("\nPress Enter to return to menu...")


    # ===== BOLIDE EVIDENTION=====
    elif choice == "9":
        bolide()
        input("\nPress Enter to return to menu...")


    # ===== CONCURENTION ANALYTICS=====
    elif choice == "10":
        concur_analytics()
        input("\nPress Enter to return to menu...")


    # ===== FASTEST LAP=====
    elif choice == "11":
        fastlap(drivers)
        input("\nPress Enter to return to menu...")


    # ===== RACE SIMULATION=====
    elif choice == "12":
        race(track)
        input("\nPress Enter to return to menu...")


    # ===== EXIT =====
    elif choice == "0":
        print("Exiting program.....")
        break

    else:
        print("Unknown option!")
        input("\nPress Enter to return to menu...")





