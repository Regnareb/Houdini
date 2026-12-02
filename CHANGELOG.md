## v0.4.2 | <sup><sub><sup><sub>2026/12/02

- Add background images to Network Panes by drag and dropping any compatible image with Ctrl/Shift/Alt pressed
- Add background image by Copy an image in the explorer and pasting it (Ctrl+V) in a Network Pane (new preference)
- Drag and drop a .hip file with the Ctrl key pressed merge the file in the scene instead of opening it
- Add a right click action on selected nodes to save them as cpio/hip
- Add a new tool "Paste and Connect to Selected": paste the clipboard nodes under each selected node and connect the top nodes of each pasted block to that selected node.
- Improve Paste Object Merge with relative paths and add path to existing selected Object Merge nodes
- **Disabled animated badges by default** since it may be causing problems with callbacks and locked nodes
- Toggle Dependency Links (Ctrl+D) can now cycle between 2 modes instead of the default 3
- Add help text to shelf tools
- Changed Compact desktop to display Geometry Spreadsheet instead of Scene Graph
- Add more granularity (hourly and daily) in the stats of nodes creation
- Better undo implementation for some tools
- Improve things under the hood for more reliability, complete overhaul of the Preferences
- Rename ready.py to uiready.py to prevent launching scripts in headless mode


## v0.4.1 | <sup><sub><sup><sub>2026/09/13

- The tool preferences are correctly applied now
- Completely rewrite the "Animated Badge": it's way more reliable and the background network images are not saved in the .hip files anymore
- Fix the shortcut of "Toggle Update Mode"
- Fix the "set specific Desktop" on open file
- The "compact" desktop is even more compact while having more stowed panels available by default : Tree View (left), Scene Graph Tree (bottom), Parameters - (right)
- Install the tools in the 'package' folder instead of the root of Houdini's preferences
- Show full changelog when installing the tool
- Add links to qLib and aeLib websites in the First Launch UI
- Fixed regression in Houdini 21 for First Launch UI


## v0.4.0 | <sup><sub><sup><sub>2026/08/31

- Add Houdini 22 compatibility
- Give the user an option to install qLib and aeLib automatically
- Change icons in shelf, add a separator between tools and prefs
- Change default shortcut for "Switch Viewports Background" to align with Maya
- Fix error when creating light nodes
- Fix a big performance issue when opening the "First Launch UI"
- Save the number of time a node is created for statistics saved in a local json
- Update the package installer to be able to install other packages automatically


## v0.3.3 | <sup><sub><sup><sub>2026/08/06

- Animated nodes are now highlighted with an icon 🔑
- Supercharge some nodes like Color, Lights, Rop Alembic:
- The color node reflects the selected colour in the background colour of the node
- Rop Alembic nodes can be versioned
- Lights nodes "enabled" parameter is reflected in their background color
- Add the menu "Tear Off Parameter Window"
- Make it possible to show the "First Launch UI"
- Fix the "Paste Merge Object" tool
- Better compatibility with studios pipeline and 456.py file
- Folders are now python version agnostic
- Better background image creation


## v0.3.2 | <sup><sub><sup><sub>2025/06/17

- Fix the update mode shortcut
- Add cursor to Scrub Timeline tool
- Add icons to shelf
- Add PySide6 compatibility
- Make "open with mplay.bat" more discreet and verbose if errors occurs
- Fix auto installer when installing from Houdini webbrowser
- Fix small bugs


## v0.3.1 | <sup><sub><sup><sub>2025/01/18

- Add Houdini 20.5/python 3.11 support
- Add an auto-installer of the tool and auto-updater in the shelf
- Improve startup of Houdini with a better management of default desktops
- Disable "on open hide other objects" at scene open because it's not yet implemented


## v0.3 | <sup><sub><sup><sub>2023/11/25

- Add Houdini 20.5/python 3.11 support
- Add an auto-installer of the tool and auto-updater in the shelf
- Improve startup of Houdini with a better management of default desktops
- Disable "on open hide other objects" at scene open because it's not yet implemented


## v0.2 | <sup><sub><sup><sub>2023/10/15

- Added python 3.7 support
- Add a tool to open image sequence with mplay directly from the file explorer
- Fix a bug with namespaces in submodule of pythonlib.
- It prevented the drag and drop of some files/nodes in the network view
- Removed the keymap file that overrides 2 keyboard shortcuts


## v0.1 | <sup><sub><sup><sub>2023/08/16

- First experimental release of the Houdini Tools
- Tested on Houdini 18.5 and 19.5 with Python 2.7 and 3.9

