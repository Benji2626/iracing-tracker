"""py -m tracker            record while you drive
py -m tracker --rebuild  rebuild the Excel file from your saved data
py -m tracker --demo     build the mock workbook with made-up data
"""
import sys

from .app import rebuild, run

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--demo" in args:
        rebuild(demo=True)
    elif "--rebuild" in args:
        rebuild()
    else:
        run()
