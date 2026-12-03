# Teach, Monsoon 2026
Lessons, reference pages, drills and notes for each course. Open `index.html` (landing page) or `plan.html` (day plan). Live site: https://teach-three-blond.vercel.app/

**The landing page is short on purpose.** It holds the next test, today's day-plan items with the next unticked one shaded, one row per course and a folded study record. Until 29 Nov 2026 it listed all 158 pages on a page 3,749 pixels tall at 1440 wide, which the user found overwhelming; it is now 920 pixels tall before any progress is recorded. A course row shows the course's next test, its lessons done and the page last opened, and the whole row opens the course map. Rows are ordered by next test. When the day plan has nothing for today, the Today card names the next test and links its course map.

**The course map is the one page per course.** `build.py` step 8 adds three things to each published map: the end-sem scope in words (`SCOPE` in `plan.py`), a status beside each lesson (quiz score, opened, not on the end-sem), and "Notes and drills". That list puts revision sheets first, then one row per reading in week order, and folds away the notes that are not on the end-sem (`END_SEM_OFF_NOTES` in `plan.py`). Where that is not quite true, `END_SEM_OFF_NOTES_LABEL` gives the fold its own heading: INT354's says "Only for the 1.5-mark questions". A drill and a read-through of one reading share a row when their filenames differ only by a trailing ` drill`. The source maps stay untouched.

**Lessons done is one count.** A lesson is done when its box on the course map is ticked, and the landing page counts those same boxes. Finishing a lesson's quiz ticks its box. A box ticked or unticked by hand is never changed, which is the rule the day plan already used for its items.

**Tracking is automatic and stays in the browser** (`localStorage` key `teach-track-v1`). `build.py` adds a small script to every published page. It records visits, active minutes (tab visible, input in the last 3 minutes) and each finished lesson quiz with its score and date. A day-plan item ticks itself when its `auto` rule in `plan.py` is met: lesson quiz finished; RECALL quiz redone on or after its day; INT301 recall by any INT301 quiz or 5 minutes of INT301 notes. The study record shows minutes over 7 and 14 days, days fully on plan and recently opened pages. Its "Save a copy" and "Load a copy" move the tracker, the day-plan ticks and every course map's ticks to another browser. Loading merges, and never removes or changes a tick.

**Dark mode is Akira** (chosen 3 Dec 2026 to replace a brown theme): a black page, pink-white text and frames, red hard shadows and a red action colour. `build.py` step 6 adds it to the 113 pages that use the shared cream tokens. It also points their text-coloured shadows, and those in each course's `assets/lesson.css`, at `--teach-shadow`, which only dark mode sets. Notes with their own dark look keep it.

Every page except the landing page has a bar at the top and the bottom: Back (the previous page, or one level up when you opened the page directly), the course map, and All courses. A course map's top bar also jumps to its notes. `build.py` step 7 adds the bar at publish time.

Test dates and the end-sem scope live in `study/_context/build/teach/plan.py` (`EXAMS`, `SCOPE`, `END_SEM_OFF`, `END_SEM_OFF_NOTES`).
Layout: `<COURSE>/` for lessons, `notes/<COURSE>/` for study notes and drills.
The pages are mirrored from the local study folder by `publish.sh`, which also runs `build.py`, pushes to GitHub and deploys to Vercel. `.vercelignore` keeps the build files off the site. Do not edit files here by hand.
Course PDFs and readings are not published.
