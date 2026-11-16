"""py -m tracker                 open Baron Lap Lab (records while you drive)
py -m tracker --demo          open the app with made-up example data
py -m tracker --rebuild       build the Excel file from your saved data
py -m tracker --test-discord  send a test message to your Discord channel
"""
import sys

from .app import main, rebuild, test_discord

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--demo" in args:
        main(demo=True)
    elif "--rebuild" in args:
        rebuild()
    elif "--test-discord" in args:
        test_discord()
    else:
        main()
