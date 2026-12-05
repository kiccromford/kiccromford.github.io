# KICC Romford welcome site

A free, fast website for first time guests of KICC Romford, hosted on GitHub Pages. The look follows `DESIGN.md` (inspired by Crossing Church and Saddleback Church).

Nobody needs to touch code to keep it up to date. Everything that changes lives in the `content` folder as pictures and plain text files. Every time a file there changes, and once every night, GitHub rebuilds the site by itself. That is how:

- **the monthly theme** switches over on the 1st of each month,
- **the verse of the day** changes every day,
- **new "I want to" pages** appear once they are marked published.

## What is in this folder

| Item | What it is | Who changes it |
| --- | --- | --- |
| `content/settings.txt` | Headline, form link, YouTube, Instagram and Facebook links, Bible version | Tech team |
| `content/themes/` | Monthly theme pictures and their text | Admin or tech team |
| `content/pathways/` | The "I want to know Jesus", "find community" and "serve" pages | Pastors with tech team |
| `content/photos/` | The main photos (church, visit, pastor, verse) and the header logo (`logo.png`) | Tech team |
| `content/pastor.txt` | The pastor's word corner message | Pastor with tech team |
| `assets/` | Styles and fonts | Only with a DESIGN.md change |
| `tools/build.py` | Turns the content into the website | Developers only |
| `tools/build_library.py` | Builds the section library (below) | Developers only |
| `design/section-library/` | A page showing every section the site can use, by name. Open `index.html` in a browser. Never published | Built by the tool, not edited by hand |
| `tests/` | Automatic checks that run before every publish; `tests/sample-content` is sample data for the checks only | Developers only |
| `.github/workflows/build-and-deploy.yml` | The nightly and on change build | Developers only |

## Setting it up on GitHub (once, about 20 minutes)

1. **Create a GitHub organisation for the church.** Sign in to github.com with your own account (with two factor authentication on), click your picture, **Your organizations**, **New organization**, **Free**. The organisation name becomes the web address: `kiccromford` gives `https://kiccromford.github.io`. Add a second person as **Owner** under **People**, and under the organisation's **Settings**, **Authentication security**, require two factor authentication for everyone. Using an organisation means nobody shares a church password.
2. **Create the repository.** In the organisation, **Repositories**, **New repository**, with the organisation as owner. Name it exactly `ORGNAME.github.io` (the organisation name, lower case). Choose **Public**. Click **Create repository**.
3. **Upload the files.** On the empty repository page click **uploading an existing file**. Open this folder on your computer, select everything inside it, including the hidden `.github` folder, and drag it onto the page. Click **Commit changes**.
   - Windows hides folders that start with a dot only in some views. If `.github` does not upload, create it by hand: **Add file**, **Create new file**, type `.github/workflows/build-and-deploy.yml` as the name, paste the contents of that file, **Commit changes**.
4. **Add the YouVersion key as a secret.** In the repository: **Settings**, **Secrets and variables**, **Actions**, **New repository secret**. Name: `YOUVERSION_APP_KEY`. Secret: paste your App Key. Click **Add secret**. The key is now hidden: not even you can read it back, and it never appears in the website.
5. **Switch on Pages.** **Settings**, **Pages**. Under **Build and deployment**, set **Source** to **GitHub Actions**.
6. **Run the first build.** Click the **Actions** tab, then **Build and deploy** on the left, then **Run workflow**, then the green **Run workflow** button. After about two minutes a green tick appears. Your site is live at `https://ORGNAME.github.io`.
7. **Protect the main branch (recommended).** **Settings**, **Branches**, **Add branch ruleset**: target `main`, tick **Block force pushes** and **Restrict deletions**.

If a run shows a red cross, click it to see which step failed. A failed test stops the old site being replaced, so the live site stays as it was.

## Day to day updates

All updates are done on github.com, in the browser. Each change goes live about two minutes after you click **Commit changes**.

### Add the monthly theme (picture and text)

1. Make the theme graphic, ideally 1920 x 1080 pixels (JPG, PNG or WebP, under 15 MB). For the website, ask for a version without the address and phone number: the site already shows them, and they are too small to read on a phone.
2. Name it after its month, year first: `2027-01.jpg` for January 2027.
3. Optional but recommended: copy `content/themes/_template.txt`, name the copy `2027-01.txt`, and fill in the title, the passage (typed out), reference, translation, a line of encouragement, and a short description of the picture. Without the text file the site shows the picture on its own.
4. On GitHub open `content`, then `themes`, then **Add file**, **Upload files**. Drag in the picture (and the text file). Click **Commit changes**.

You can upload several months in advance. On the 1st of each month the site switches by itself. If a month has nothing, the site keeps showing the most recent theme.

### Edit text (settings, pathways, theme text)

Open the file on GitHub, click the **pencil** icon, change the words after the colons, click **Commit changes**. Lines starting with `#` are notes and are ignored.

### Publish an "I want to" page

Open `content/pathways/know-jesus.txt` (or `find-community.txt`, `serve.txt`), fill in every line, change `Published: no` to `Published: yes`, and commit. A page with missing text stays hidden. To add a photo, upload a picture with the same name, for example `know-jesus.jpg`, into the same folder.

### Update the pastor's word

Each month's theme text file has a `Word from the pastor:` line for a word linked to that month's theme. It only shows once `Pastor approved:` is changed to `yes`, so a draft never goes live by mistake. When there is no approved monthly word, the standing message in `content/pastor.txt` shows instead. The site adds "Thank you for worshipping with us." at the end by itself. Use only words the pastor has written or approved.

### Daily verses that match the theme

In the month's theme text file, under `Daily verses:`, add lines such as `4: Philippians 4:13`. The site fetches the words itself. Full steps are in `content/themes/HOW TO ADD A THEME.txt`.

### Replace a main photo

Upload a new picture into `content/photos` with exactly the same name (`church.jpg`, `visit.jpg`, `pastor.jpg` or `verse.jpg` for the open Bible picture beside the verse of the day). Use only photos where anyone clearly shown has agreed. The build removes location and camera data and resizes the photo for you.

## Before going live: checklist

- [ ] Replace the three placeholder photos in `content/photos`
- [x] Microsoft Form link in `content/settings.txt`
- [x] YouTube live link in `content/settings.txt`
- [ ] Add the pastor's message to `content/pastor.txt`
- [ ] Add `verse.jpg` (open Bible picture)
- [ ] Add daily verses to this month's theme file (optional)
- [ ] Add the `YOUVERSION_APP_KEY` secret
- [ ] Add this month's theme
- [ ] Check the site on a phone

## The site editor (for the pastor)

`https://kiccromford.github.io/admin` is a simple editing page. The pastor signs in with his GitHub account and can:

- write the **Sunday word** (up to 420 characters; the newest word dated on or before today shows on the welcome page)
- add the **theme of the month** (picture, title, passage, reference and optional daily verses)

Each save goes straight into this repository and the site updates in about two minutes. Everything the editor saves is checked by the build: an over long word, a bad month or an unsafe picture name is skipped and the site keeps what it had.

The editor is Sveltia CMS 5.4.1, copied unchanged into `assets/admin` and recorded in `secure-build/third-party.toml`. Its sign in helper runs as a free Cloudflare Worker. Setting it up, and the pastor's own instructions, are in the hosting guide. The editor stays switched off until `Editor sign in helper:` in `content/settings.txt` holds the Worker's address.

Never edit the files in `assets/admin`. To update the editor, run the intake check on the new version first.

## The section library

Every part of the home page is a named section: **Hero, Card panel, Three columns, Theme panel, Verse of the day, Info panel, Pastor's word, Connect card and footer**. To see them all on one page, open `design/section-library/index.html` in a browser. To plan a new page or change the order, list the section names in the order you want, for example "Hero, Three columns, Info panel, Connect card". All sections share one set of corner, edge and spacing sizes, so any order still looks like one site. Those sizes live at the top of `assets/css/site.css` and are explained in DESIGN.md under "Space and shape".

After changing the styles, rebuild the library with `python3 tools/build_library.py` (see "Running it on a computer").

## Letting the admin team help

Admin team members can create free GitHub accounts with their Microsoft email address. Invite each one to the organisation under **People** as a **Member**, then in the repository add them under **Settings**, **Collaborators and teams**, **Add people** with the **Write** role. They cannot change settings or see the key. They only need the "Add the monthly theme" steps above.

## Running it on a computer (optional, for developers)

```bash
python3 -m pip install --only-binary :all: --require-hashes -r requirements-build.txt
python3 -m unittest discover -s tests -v
python3 tools/build.py                      # builds into dist/
python3 -m http.server -d dist 8000          # open http://localhost:8000
```

The requirements file holds the fingerprint of the Linux wheel used by GitHub. On a Mac or Windows computer, install Pillow 12.3.0 normally instead.

## Good to know

- **Nightly builds pause after 60 days without changes.** GitHub stops scheduled runs in a repository that has had no commits for 60 days, and sends an email first. Adding a monthly theme counts as a change, so this only happens if themes stop being added. To restart: **Actions**, **Build and deploy**, **Enable workflow**.
- **The verse of the day fails safely.** If YouVersion cannot be reached, the page shows a "Read today's verse" button instead, and the build still publishes.
- **No visitor data is collected by this site.** There are no cookies, trackers, scripts or embedded maps or videos. Guest details go only into the Microsoft Form.

## Security notes (Securxpert secure build checklist)

- **AC05 output encoding:** every word from the content files is escaped before it goes into the page; links must be https, and the form link must be a Microsoft Forms address. A content security policy blocks all scripts.
- **AC08 secrets:** the YouVersion key lives only in GitHub's secret store and is passed only to the build step. It is never written into the site or the logs.
- **AC09 supply chain:** the one build dependency (Pillow) is pinned by fingerprint, and every GitHub action is pinned to an exact commit. Self hosted fonts (Inter and Montserrat, SIL Open Font Licence, from @fontsource 5.3.0) are included with their licence files.
- **Uploads:** pictures are decoded and re-encoded, which drops hidden data and anything that is not a real image; files over 15 MB or 50 million pixels are refused.
