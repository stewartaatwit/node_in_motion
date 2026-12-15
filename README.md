This program runs best in the Windows Terminal. Ensure that you download this file and be aware of its location on your computer
Pre-Steps:
- Get a group of 2 or more
- Ensure ports aren't being used by another process. If they are, use another port and inform your group mates
- Choose who you would like to be your primary node. Ensure that everyone has unique primary nodes.
  Example: if A, B and C run this program and A chooses B as its primary, B should not choose A as its primary; C may not be able to communicate with
  them if it isn't the sender

Steps:

1. Go through the folders in which the file resides. Open the Terminal from there.
    OR open your terminal and navigate through Windows commands to the folders that directly hold your file
2. Ensure that python is already installed in your terminal
3. Type in "py Rnode_in_motion.py" or "python Rnode_in_motion.py"
4. Follow the instructions for typing in your name, IP address, ports, # of neighbours you have etc.
5. Ensure that the name of your neighbors directly matches the names that they have chosen for themselves
6. Enter your agreed-upon primary node 
7. Ensure that you see an "alive message", a "HEARTBEATS SENT TO [neighbor]" and "HEARTBEATS RECEIVED FROM [neighbor]" from ALL your neighbors.
   They should see an "alive message" from you as well. 
9. Choose a command between SEND, FILE or QUIT to send either a message or a file or to close your node.
10. Once finished, close your node by typing "quit" or "Quit" (it is not case sensitive) and exit the terminal.
