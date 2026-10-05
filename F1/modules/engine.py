# modules/engine.py

def mode():
        engine_mode = input("Which mode is engine: Race, Qualy or Eco? ")
        def mode(engine_mode):
                match engine_mode.title():
                    case "Race": print(r'100% strenght')
                    case "Qualy": print(r'100% strenght + ERS')
                    case "Eco": print("Fuel economy active")
                    case _: print("Undefined mode")
        mode(engine_mode)