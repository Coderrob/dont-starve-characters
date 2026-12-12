# 6. Share your character

Your character works. Now you can add them to this repository so other people can play
them too.

## Step 1: Update your character's README

Your folder has a `README.md` copied from Isla. Players read it to learn how to install
your character. Open it and:

1. Change Isla's name and description to your character's.
2. Change the powers list.
3. Read every step and change anything that still talks about Isla.

## Step 2: Add your character to the main README

Open the `README.md` at the top of the repository (not the one in your folder).

1. In the table at the top, add a row for your character. Copy Isla's row and change it.
2. Under **Meet the characters**, add a short profile. Copy Isla's and change the words.
   Change the picture to your character's portrait, `brave_bea/bigportraits/brave_bea.png`,
   and write what it shows in the `alt="..."` part. People who can't see pictures hear
   that description read out loud.

## Step 3: Check what you're sharing

This repository is **public**. Anyone on the internet can see everything in it.

- [ ] No photos of real people.
- [ ] No private names, addresses or other personal information.
- [ ] No files you don't have the right to share.

To see every file you're about to share, run:

```sh
git status
```

## Step 4: Send it in

You share changes by making a **pull request**. A pull request asks the repository's owner
to add your changes. They can look at them and ask questions first.

```sh
git checkout -b add-brave-bea
git add brave_bea README.md
git commit -m "Add Brave Bea"
git push -u origin add-brave-bea
```

Then open the repository on GitHub. Click **Compare & pull request**. Describe your
character and how you tested them, and click **Create pull request**.

If you can't push to this repository, ask the owner to add you, or make your own copy
(a **fork**) on GitHub and push to that.

## You did it!

You planned a character, wrote their code, made their art and tested them in the game.
Ideas for what to try next:

- Write more lines in your character's voice.
- Add a new power.
- Give them a special item that only they can make.
