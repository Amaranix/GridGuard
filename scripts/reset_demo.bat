@echo off
rem Remet la demonstration GridGuard a zero : controles planifies et resultats saisis effaces,
rem tous les services relances (simulateur et couche speed compris).
rem Le registre RGPD n'est pas vide et un client efface ne revient pas : l'effacement est definitif par conception.
cd /d "%~dp0.."

echo [1/2] Suppression des controles planifies et des resultats saisis...
rem Debezium propage aussi ces suppressions a silver.inspections : le prochain reentrainement ne les verra plus.
docker compose exec -T postgres psql -U gridguard -d gridguard -c "DELETE FROM inspections;"
if errorlevel 1 (
  echo Echec : la pile est-elle demarree ? Lancez d'abord : docker compose --profile live up -d
  exit /b 1
)

rem Un recalcul batch met la couche speed en pause pour tenir dans 8 Go : la relancer maintenant saturerait la memoire.
curl.exe -s -m 20 -u admin:admin "http://localhost:8081/api/v1/dags/~/dagRuns?state=running&limit=100" | findstr /C:"gridguard_daily" /C:"gridguard_retrain" >nul
if not errorlevel 1 (
  echo [2/2] Un recalcul batch tourne dans Airflow : la couche temps reel est en pause et repartira seule a la fin.
  echo Suivi : http://localhost:8081 ^(admin / admin^)
  goto fin
)

echo [2/2] Relance de tous les services, simulateur et couche speed compris...
docker compose --profile live up -d

:fin
echo.
echo Demo remise a zero. Rechargez http://localhost:3000 dans le navigateur (F5).
