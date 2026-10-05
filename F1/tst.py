def race(track):
    found = False  # da proverimo da li je staza pronađena
    try:
        with open("records.py", "r") as rec:
            for line in rec:
                fields = line.strip().split(',')
                if fields[0].lower() == track.lower():  # neosetljivo na velika/mala slova
                    print(f"Staza: {fields[0]}\nGP: {fields[1]}\nVreme: {fields[2]}\nVozač: {fields[3]}\nTim: {fields[4]}\nGodina: {fields[5]}\n")
                    found = True
                    break  # prekini nakon prvog poklapanja
        if not found:
            print(f"Staza '{track}' nije pronađena u records.csv")
    except FileNotFoundError:
        print("fajl nije pronadjen")


    d = []  
    t = []  
    for i in range(5):
        d.append(input(f"Unesi {i+1}. vozaca: "))
        t.append(float(input(f'Unesi vreme {i+1}. vozaca: ')))  
    race = {d[i]: t[i] for i in range(len(d))}  # Kreiranje rečnika

    sorted_race = sorted(race.items(), key=lambda x: x[1])  # Sortiranje prema vremenu
    
    # Ispis rezultata
    print("\nRezultati trke:")
    print(f"{'Pozicija':<10} {'Vozač':<20} {'Vreme':<10}")
    print("-" * 40)
    for i, (k, v) in enumerate(sorted_race, start=1):
        print(f"{i:<10} {k:<20} {v:10.3f}")

    # Formatiranje podataka za upis u fajl
    results = "Rezultati trke:\n"
    results += f"{'Pozicija':<10} {'Vozač':<20} {'Vreme':<10}\n"
    results += "-" * 40 + "\n"
    for i, (k, v) in enumerate(sorted_race, start=1):
        results += f"{i:<10} {k:<20} {v:10.3f}\n"
    
    # Zapisivanje u fajl
    with open('results.txt', 'w', encoding='utf-8') as f:
        f.write(results)  # Upisivanje formatiranog teksta u fajl
