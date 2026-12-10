# Playing on Boats 'N Hoes

You no longer need to download mods by hand. Prism Launcher keeps your mods in sync
with the server automatically, every time you hit Play.

## One-time setup (about 5 minutes)

1. **Install Prism Launcher** from <https://prismlauncher.org/download/>. It's free and open source.
2. Open Prism and **sign in with your Microsoft account**. Click the account button in the top right, then **Manage Accounts → Add Microsoft**.
3. **Download the instance:** go to
   <https://github.com/maxmason0322/boats-n-hoes/releases/tag/prism-instance>
   and download **`BoatsNHoes-Prism.zip`**. Don't unzip it.
4. **Drag the zip into the Prism window**, or use **Add Instance → Import** and pick the zip. Click OK.
5. **Double-click "Boats 'N Hoes"** to launch. The first launch shows a small window that downloads the
   mods. That's the auto-updater. Later launches only download what changed.
6. **Add the server** in Multiplayer, using the same address as before.

Your old mods folder for the normal Minecraft launcher isn't used anymore. You can delete it if you like.

## Day to day

- **Just launch from Prism.** You'll always have exactly the mods the server has.
- Mod updates happen overnight. If someone says "the server updated", restart your game.
- **Shaders:** Iris is included. To add a shader pack, right-click the instance → **Folder**,
  then put the shader zip in `shaderpacks`.

## When Minecraft itself updates (e.g. 26.3 → 26.4)

The bot posts in Discord a day ahead. After the server upgrades:

1. In Prism, right-click **Boats 'N Hoes** → **Edit** → **Version**.
2. Select **Minecraft** → **Change version** → pick the new version from the Discord message.
3. Select **Fabric Loader** → **Change version** → pick the version from the Discord message.
4. Close the window and launch. The mods update on their own.

(Alternatively, download the zip from step 3 again and import it as a new instance.)

## The task board

Things we want to build or do in the world live on the
[task board](https://github.com/users/maxmason0322/projects). Manage it from Minecraft chat:

| Command | What it does |
|---|---|
| `!task add Build a lighthouse at spawn` | Adds a task |
| `!task list` | Shows open tasks |
| `!task show 12` | Shows task #12 and its link |
| `!task start 12` | Marks #12 as In Progress |
| `!task done 12` | Marks #12 as Done |
| `!task todo 12` | Moves #12 back to Todo |
| `!task note 12 need 3 stacks of glass` | Adds a comment to #12 |
