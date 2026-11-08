# ESTIN e-learning assistant

An exploratory project for a local command-line tool and MCP server that help ESTIN students access the Moodle courses and resources available to their own accounts.

**Status: investigation only. There is no working client or MCP server yet.**

## What we know

- The platform is Moodle at <https://elearn.estin.dz/> and offers Google sign-in for ESTIN accounts.
- Enrolled courses are visible at `/my/courses.php` after signing in.
- The course page shown in the screenshots contains sections and PDF resources. A PDF is delivered via a Moodle `pluginfile.php` URL.
- Browser login and PDF access have been confirmed by the user. We have not yet tested the Moodle mobile API, a programmatic login, or a programmatic download.

## Initial goals

1. Find a supported way for each student to authenticate locally, without giving this project their Google password.
2. List the student's enrolled courses and the resources in each course.
3. Download selected PDFs using the student's own permissions.
4. Provide both a terminal interface and a local MCP server backed by the same functionality.

Investigate the official Moodle mobile service first if available; otherwise investigate a user-driven browser session. The implementation depends on what the school server supports. Access should respect school policies and course permissions.

## Privacy and safety

Never share Google passwords, verification codes, browser cookies, Moodle tokens, or authenticated browser profiles. Session credentials grant account access and must stay local, outside the repository and logs. Downloaded documents may be private or copyrighted; do not commit or redistribute them without permission. When connecting an AI agent, be aware that the agent may send retrieved content to its configured model provider.
