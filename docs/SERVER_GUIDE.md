# Server guide

How to set up, watch and repair the server of the closed alpha. You need a computer with a terminal and about two hours for the first setup. Commands are typed on the server unless the text says otherwise.

**Not proven yet:** the files in `deploy/` have not run on a real Linux server so far. The parts inside them (database users, backups, restoring, watcher) are tested on Windows, and a job for GitHub that sets up the whole server is prepared. Do section 6 once before you invite anybody.

## 1. What to order

| What | Need |
|---|---|
| Server | Ubuntu 24.04 or Debian 13, 4 processor cores, 8 GB memory, 80 GB disk, in a data center in the region of your players |
| Domain name | Any. One name such as `game.example.com` must point to the server |
| Email service | One that gives you an SMTP address, a user and a password. The game sends only codes and warnings, a few a day |
| Second place for backups | About 20 GB that can be reached with SSH and rsync, **at another provider or at least in another building** |
| Check from outside | Any service that opens a web address every few minutes and writes to you if it fails |

The sizes are estimates from tests on a PC, with room to spare. The backups hold the email addresses of your players, so the second place must belong to you.

## 2. Prepare the server

1. Create the server with your SSH key, not with a password.
2. At the domain provider, add an **A record** for the game's name with the address of the server. Do not add an AAAA record: the server would then see all players on IPv6 as one person and slow them down together.
3. Sign in to the server, then:

```
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y git unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades      # answer yes: security updates install themselves
```

4. Install Docker as described at https://docs.docker.com/engine/install/ for your system. `sudo docker compose version` must show a number.
5. In the firewall of the provider, allow incoming connections only on the ports 22, 80 and 443.

## 3. Settings

```
git clone https://github.com/dream107145/develop-of-the-planet.git
cd develop-of-the-planet
python3 deploy/new_env.py
nano deploy/.env
```

Fill in the first lines of `deploy/.env`: the domain, your address for warnings, the email service, and the second place for backups. The passwords at the end are already made. **Keep a copy of this file in a password manager.** It must never be sent to anybody or put into Git.

For the second place, make a key that is only used for backups:

```
ssh-keygen -t ed25519 -N "" -f deploy/keys/id_ed25519
ssh-keyscan -p 22 HOST > deploy/keys/known_hosts      # the host and port of the second place
sudo chown -R 1000 deploy/keys
```

Compare the printed key of the host with the one your provider publishes. Then add the contents of `deploy/keys/id_ed25519.pub` at the second place.

## 4. Start

All other commands belong into the folder `deploy`:

```
cd deploy
sudo docker compose up -d --build
sudo docker compose ps                                # everything runs, "prepare" has ended
sudo docker compose exec api python -m app.admin create-planet --name "Alpha" --seed 5 --computers 24 --speed 4
sudo docker compose exec api python -m app.admin invite --count 1 --note "me"
```

- Open `https://YOUR-NAME/api/v1/health` in a browser. It must say `"status":"ok"`.
- Create your own account in the game with the invitation, and then make it the administrator: `sudo docker compose exec api python -m app.admin make-admin YOUR-EMAIL`. Put the shown key into an authenticator app.
- Open `https://YOUR-NAME/owner` and sign in. This is your page: warnings, backups, and how the planet's economy is doing.
- Give the outside service the address `https://YOUR-NAME/api/v1/watch`. It is fine only while the watcher runs and finds nothing wrong. This is the only warning you get if the whole server is gone.

All commands for invitations, reports and reviews in the [README](../README.md) work the same way, with `sudo docker compose exec api` in front.

## 5. Every week, and updates

Look at your page once a week. The server makes a backup every ten minutes, keeps all of the last day and one a day for 30 days, copies them to the second place, and restores one into a separate database every week to prove that it works.

An update, best announced to the players the day before:

```
git pull
sudo docker compose build
sudo docker compose exec backup python -m app.workers.backup now
sudo docker compose stop api clock
sudo docker compose up -d
```

If something is wrong afterwards, go back: note the present version with `git log -1` **before** `git pull`. Then restore the backup from before the update as in section 6, with the old version checked out.

## 6. Restore

**Try this once before the first invitation, with the clock in your hand.** Allowed are 15 minutes of lost play and 4 hours of work.

On a new server: do sections 2 and 3, but copy your saved `.env` instead of making a new one. Then start only the database and bring the backups back:

```
sudo docker compose build
sudo docker compose up -d db
sudo docker compose run --rm --no-deps backup sh -c 'rsync -a "$BACKUP_COPY_TO/" /backups/'
```

On the old server, if only the database is broken, keep the broken one until everything works again:

```
sudo docker compose stop api clock watch backup
sudo docker compose exec db psql -U postgres -c "ALTER DATABASE planet RENAME TO planet_broken" -c "CREATE DATABASE planet OWNER game"
```

Then, in both cases:

```
sudo docker compose run --rm --no-deps backup python -m app.workers.backup list
sudo ./restore.sh planet-TIME.dump                    # the newest one that is good
sudo docker compose up -d
```

`restore.sh` refuses a database that already holds something, and a backup that was changed. It ends with "All rows and sums match".

The clock then catches up on every hour that was missed. If the break was long, you can skip those hours instead: run `sudo docker compose run --rm api python -m app.admin set-speed 4` before the last command.

Tell the players from which moment the planet goes on.

## 7. What to do about a warning

A warning comes by email when something is wrong for two minutes, again after a day, and once more when it is over.

| Warning | First steps |
|---|---|
| clock | `docker compose logs --tail 50 clock`. After a restart the planet may just be catching up. Otherwise `docker compose restart clock`. No hour is lost or counted twice |
| sums | The most serious one: money or goods do not add up. Stop the clock and the game with `docker compose stop clock api`, make a backup, and keep the logs. Do not correct a balance by hand. Look for the cause first |
| backup | The text holds the error. Often the disk is full |
| copy | The second place cannot be reached, is full, or refuses the key |
| drill | The newest backup could not be restored. Make a new one with `python -m app.workers.backup now`, then try `drill` |
| disk | `df -h` and `docker system df`. `docker image prune` removes old versions of the game. Never run `docker volume prune`: that can delete the planet |
| server, database | `docker compose ps` and `docker compose logs --tail 50 api db`, then `docker compose up -d` |
| waiting | Nothing is broken. A report, an appeal or an unusual trade waits for you |

If somebody may have entered the server: stop it at the provider, do not delete it, set up a new one with **new** passwords and keys, restore, and tell the players. If personal data may have leaked, the law can require a report within a short time, in the EU 72 hours.
