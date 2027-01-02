rows=[("Alien",1243.65,897.95,9.23),("Amidar",1563.54,927.00,9.37),("BankHeist",1514.98,1101.00,9.42),("Breakout",3821.06,2634.00,11.02),("ChopperCommand",1340.64,684.00,9.18),("CrazyClimber",413.23,208.00,8.59),("Freeway",366.87,231.25,8.58),("Hero",1191.81,686.00,9.12),("Jamesbond",2133.88,1011.00,9.64),("Krull",805.92,438.00,8.85),("MsPacman",1456.50,1006.10,9.36),("Pong",260.83,312.00,8.57),("Qbert",2263.39,1626.00,9.95),("Seaquest",1389.57,768.00,9.23),("UpNDown",1447.75,1011.00,9.36),("HalfCheetah",978.16,524.98,8.96),("Hopper",5693.25,3611.96,12.21),("Humanoid",25387.59,7477.76,22.03),("HumanoidStandup",2061.12,610.47,9.45),("Walker2d",4422.74,2475.20,11.21)]
for n,i,o,t in rows:
 c=25/3+(i+o)/2400
 print(n,round(c,2),t,round(c,2)==t)
print("matches",sum(round(25/3+(i+o)/2400,2)==t for _,i,o,t in rows),"/",len(rows))
print("max_abs",max(abs(25/3+(i+o)/2400-t) for _,i,o,t in rows))
