# Writing rules for the docs

All text in the docs uses ASD-STE100 Simplified Technical English (STE).
This page is a short version of the rules, in our words.
It also has the project word list and the page types.

The official specification and dictionary are at <https://www.asd-ste100.org>.
This page does not replace them.
When a case is not on this page, use the specification.

## Scope

These parts follow the rules:

- All prose in `content/`: paragraphs, list items, table cells, headings, card subtitles and notes.
- The front matter `title` and `description`.
- The text in `readme.md`, `STE.md` and the pull request text for a docs change.

These parts stay as they are:

- Fenced code blocks and their comments.
- Command output.
- File names, paths, flags, environment variables, API names and field names.
- Product and company names.

A rewrite must not change one character inside a fenced code block, unless a person asks for it.
The script `scripts/ste-code-guard.py` checks this. A pull request that must change a code block gets the label `code-change`.

## Page types

Each page, or each part of a page, is one of two types.

| Type | Use it for | Limit for a sentence |
| --- | --- | --- |
| Step | A numbered list that the reader follows | 20 words |
| Description | An explanation, a table cell, a note | 25 words |

Other limits:

- A paragraph has at most 6 sentences.
- A step has one instruction. If the reader must do two things, make two steps.
- Write the action first: "Open the file.", not "In the next step you can open the file."
- A warning or a caution comes before the step it is about.
- A note comes after the text it is about.
- Use the labels **WARNING**, **CAUTION** and **NOTE**, in this form: `> **NOTE:** text`.

## Rules for sentences

1. Use short, direct sentences. Put the subject first.
2. Use the active voice. Write "The kernel refuses the call.", not "The call is refused." Use the passive only when the person or thing that acts is not known or not important.
3. Use the simple present, simple past and simple future tenses. Do not use the perfect or progressive tenses.
4. Do not use the *-ing* form as a verb. Use the *-ing* form only in a technical name, such as "logging".
5. Use the articles *a*, *an* and *the*. Do not leave them out.
6. Use one word for one meaning. Use the same word for the same thing on every page.
7. Do not use a contraction. Write "do not", not "don't".
8. Do not use a semicolon. Write two sentences.
9. Do not use a Latin abbreviation (*e.g.*, *i.e.*, *etc.*). Write "for example" or "that is", and list all the items.
10. Do not use a phrasal verb with more than one meaning. Use the plain verb: "start", not "kick off".
11. Use *must* for a rule that the reader must obey. Use *can* for something that is possible. Do not use *should* for a rule.
12. Give the number and the unit for a value, for example "30 seconds". Do not write "a few" or "soon".
13. Use the same noun group each time. Do not make a long noun group of more than three words. Use *of* or *for* to break it up.
14. Start a paragraph with its main point.
15. Make a condition clear. Put it first: "If the feature is off, the kernel returns 503."

## Project word list

Each name in this list has one meaning on every page.
A name on the left is an approved technical name.
Do not use another word for the same thing.

| Name | Meaning |
| --- | --- |
| kernel | The program that sits between the features and shared resources. It does the same checks on every call. |
| `kernelctl` | The command-line program that makes projects and controls a kernel. |
| feature | A Go package with operations. The kernel can switch a feature on or off. |
| operation | One call that a feature accepts. It has a name and an access level. |
| access level | The sign-in rule of an operation: `Public`, `User`, `Admin` or `Internal`. |
| scope | A permission string that an operation can require. An operation with `Requires` needs it. |
| tenant | One customer or group of users. A feature can be on or off for one tenant. |
| admin token | The secret that gives access to the admin API. |
| admin API | The HTTP routes under `/admin`. They control a running kernel. |
| guard | A check that runs before an operation. It returns an error or nothing. |
| policy | The file of rules that the kernel reads to allow or refuse calls. |
| runner | A process or a function that the kernel starts and stops with the feature. |
| workflow | A long task with many steps. A workflow engine runs it and keeps its state. |
| battery | An integration that the kernel plugs into, for example a database, a cache or a broker. |
| adapter | The code that connects the kernel to one battery. |
| rollout | The share of users, from 0 to 100 percent, that get a feature. |
| drain | The state in which the kernel finishes the calls in progress and takes no new calls. |
| config hash | A short value that identifies one set of settings. Two kernels with the same config hash have the same settings. |
| instance | One running copy of a kernel. |
| fleet | All the kernels that one dashboard watches. |
| dashboard | The separate service that shows a fleet of kernels. |
| embedded | The layout in which the kernel is a library inside your program. |
| default layout | The layout in which the ready-made `kernel` program runs next to your features process. |

## Words we replace

The checker reads the list in `scripts/ste-words.txt`.
Each line has a word, then `=>`, then the word to use.
Some examples:

| Do not use | Use |
| --- | --- |
| utilize | use |
| approximately | about |
| ensure | make sure |
| prior to | before |
| in order to | to |
| via | with, through |
| perform | do |
| obtain | get |
| provide | give |
| commence, initiate | start |
| terminate | stop |
| subsequently | then, after that |

Add a word to the list when a review finds it.
The list is not the full STE dictionary.
A word that is not on the list can still be wrong.
A reviewer reads each page for this.

## Checks before a pull request

- [ ] Each sentence is at or under the limit for its page type.
- [ ] No paragraph has more than 6 sentences.
- [ ] Each step has one instruction.
- [ ] Each project name has the same meaning as in the list above.
- [ ] No semicolon, contraction or Latin abbreviation.
- [ ] `python3 scripts/ste-check.py` reports no error for the changed pages.
- [ ] `python3 scripts/ste-code-guard.py` passes.
- [ ] The Hugo build has no error and no broken link.
- [ ] Each fact is unchanged: version numbers, defaults, names, limits and the order of steps.
