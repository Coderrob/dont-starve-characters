# Make your own Don't Starve Together character

These guides show you how to make a brand-new character for Don't Starve Together, from
the first idea all the way to playing as them in the game. You don't need to know how to
code yet. You will copy a character that already works (Awesome Isla), then change it,
one small step at a time.

## What you will make

A character mod. A **mod** is a folder of files that adds something new to the game. Your
character mod will have:

- **Art**: how your character looks, walking around and in the menus.
- **Code**: what your character can do, like never getting hungry or walking fast.
- **Words**: your character's name, story and the things they say.

## What you need

- **Don't Starve Together** on Steam, on a Windows computer.
- **Git for Windows**, from <https://git-scm.com>. It comes with **Git Bash**, a window where
  you type commands. Every command in these guides is typed into Git Bash.
- **Python 3.10 or newer**, from <https://www.python.org>. When you install it, tick the box that says
  **Add Python to PATH**. The art tools are Python programs.
- **A text editor** for code, like Visual Studio Code (free). Notepad works too.
- **A drawing or painting of your character.** You can paint it yourself, on paper or on a
  computer. Guide 1 explains what it should look like.
- **This repository** on your computer. In Git Bash, type:

  ```sh
  git clone https://github.com/Coderrob/dont-starve-characters.git
  cd dont-starve-characters
  ```

## The steps

Do them in order. Each guide ends by telling you how to check your work.

1. [Plan your character](1-plan-your-character.md): pick a name, a personality and
   powers, and make the painting.
2. [Copy a character to start from](2-copy-a-character.md): copy Isla's folder and give
   everything your character's name.
3. [Write the code](3-write-the-code.md): set your character's name, story, stats, powers
   and the things they say.
4. [Make the art](4-make-the-art.md): turn your painting into game art with the tools.
5. [Test your character](5-test-your-character.md): put them in the game and check that
   everything works.
6. [Share your character](6-share-your-character.md): add them to this repository so
   others can play.

## Words you will see

| Word | What it means |
| --- | --- |
| **mod** | A folder that adds something new to the game. |
| **folder name** | Your character's short name, like `brave_bea`. Lowercase letters, numbers and `_` only. No spaces. |
| **prefab** | The game's word for a thing it can make, like a character, a tree or a spider. |
| **Lua** | The coding language the game uses. Files ending in `.lua` are Lua code. |
| **sprite** | One small picture of a body part, like a hand or a face. The game moves sprites to animate your character. |
| **build** | One file that holds all of a character's sprites, ready for the game. It's the `.zip` file in `anim/`. |
| **atlas** | A big picture with many small pictures packed into it, plus a list of where each one is. |
| **Git Bash** | A window where you type commands. Right-click a folder and pick **Open Git Bash here**. |
| **terminal** / **command** | The Git Bash window / a line you type in it and run by pressing Enter. |

## If you get stuck

- Read the error message slowly. It usually names the file and line that went wrong.
- Undo your last change and try again. Small changes are easier to fix.
- Compare your file with Isla's in `awesome_isla/`. Her files always work.
- Ask a grown-up or a friend who codes to look at it with you.
