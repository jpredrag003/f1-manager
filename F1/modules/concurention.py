# modules/concurention.py
def analytics():
        my_tires = {"soft", "medium", "hard"}
        conc_tires = {"soft", "wet"}
        print("Which tires do we and the competition use: ", my_tires & conc_tires)
        print("Which tires do we use only: ", my_tires - conc_tires)
