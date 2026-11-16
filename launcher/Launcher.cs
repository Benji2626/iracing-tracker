// Baron Lap Lab.exe: a small launcher that finds the app folder and starts "py -m tracker" with no console window.
// Python does all the work and saving, so this .exe never writes any files.
// Build it with "Build Exe.bat".
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

class Launcher
{
    const string Name = "Baron Lap Lab";

    [STAThread]
    static int Main(string[] args)
    {
        string folder = FindAppFolder();
        if (folder == null)
        {
            Fail("Couldn't find the Baron Lap Lab folder.\n\nKeep it at Documents\\Baron Lap Lab (or Documents\\iRacing Tracker), " +
                 "or put this .exe inside it.");
            return 1;
        }
        try
        {
            // first run: install the Python packages the app needs, in a window so you can see it working
            if (Run("py", "-c \"import irsdk, openpyxl, yaml\"", folder, true) != 0)
            {
                var pip = new ProcessStartInfo("cmd.exe",
                    "/c title Baron Lap Lab - first-time setup & echo Installing what Baron Lap Lab needs (first run only)... & " +
                    "py -m pip install -r requirements.txt & if errorlevel 1 pause")
                { WorkingDirectory = folder, UseShellExecute = true };
                using (var p = Process.Start(pip)) p.WaitForExit();
            }
            string extra = args.Length > 0 ? " " + string.Join(" ", args) : "";
            // python.exe with its console hidden (rather than pythonw.exe): it's the program people have usually already
            // allowed through Windows' Controlled Folder Access, which guards the Documents folder
            Process.Start(new ProcessStartInfo("py", "-m tracker" + extra)
                          { WorkingDirectory = folder, UseShellExecute = false, CreateNoWindow = true });
            return 0;
        }
        catch (System.ComponentModel.Win32Exception)
        {
            Fail("Python isn't installed. Get it from python.org (the default options are fine), then try again.");
            return 1;
        }
    }

    static string FindAppFolder()
    {
        string docs = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
        foreach (string dir in new[] { AppDomain.CurrentDomain.BaseDirectory, Path.Combine(docs, Name),
                                       Path.Combine(docs, "iRacing Tracker") })
            if (Directory.Exists(Path.Combine(dir, "tracker")))
                return dir;
        return null;
    }

    static int Run(string exe, string arguments, string folder, bool hidden)
    {
        var info = new ProcessStartInfo(exe, arguments) { WorkingDirectory = folder, UseShellExecute = false, CreateNoWindow = hidden };
        using (Process p = Process.Start(info))
        {
            p.WaitForExit();
            return p.ExitCode;
        }
    }

    static void Fail(string message)
    {
        MessageBox.Show(message, Name, MessageBoxButtons.OK, MessageBoxIcon.Error);
    }
}
