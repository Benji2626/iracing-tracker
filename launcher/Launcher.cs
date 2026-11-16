// iRacing Tracker.exe: a small launcher that finds the tracker folder and runs "py -m tracker" in this window.
// Python itself does all the work (and the saving), so this .exe never writes any files.
// Build it with "Build Exe.bat".
using System;
using System.Diagnostics;
using System.IO;

class Launcher
{
    static int Main(string[] args)
    {
        Console.Title = "iRacing Tracker";
        // Ctrl+C is meant for the tracker, so the launcher stays open and waits for it to finish saving.
        Console.CancelKeyPress += (s, e) => e.Cancel = true;
        Console.WriteLine("Starting iRacing Tracker...");

        string folder = FindTrackerFolder();
        if (folder == null)
        {
            Console.WriteLine("Couldn't find the iRacing Tracker folder.");
            Console.WriteLine("Keep it at Documents\\iRacing Tracker, or put this .exe inside it.");
            return Finish(1);
        }

        try
        {
            if (Run(folder, "-c \"import irsdk, openpyxl, yaml\"", true) != 0)
            {
                Console.WriteLine("Installing what the tracker needs - first run only...");
                Run(folder, "-m pip install -r requirements.txt", false);
            }
            string extra = args.Length > 0 ? " " + string.Join(" ", args) : "";
            return Finish(Run(folder, "-m tracker" + extra, false));
        }
        catch (System.ComponentModel.Win32Exception)
        {
            Console.WriteLine("Python isn't installed. Get it from python.org, then try again.");
            return Finish(1);
        }
    }

    static string FindTrackerFolder()
    {
        string here = AppDomain.CurrentDomain.BaseDirectory;
        string docs = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), "iRacing Tracker");
        foreach (string dir in new[] { here, docs })
            if (Directory.Exists(Path.Combine(dir, "tracker")))
                return dir;
        return null;
    }

    static int Run(string folder, string arguments, bool quiet)
    {
        var info = new ProcessStartInfo("py", arguments)
        {
            WorkingDirectory = folder,
            UseShellExecute = false,
            RedirectStandardOutput = quiet,
            RedirectStandardError = quiet,
        };
        using (Process p = Process.Start(info))
        {
            if (quiet)
            {
                p.StandardOutput.ReadToEnd();
                p.StandardError.ReadToEnd();
            }
            p.WaitForExit();
            return p.ExitCode;
        }
    }

    static int Finish(int code)
    {
        Console.WriteLine();
        Console.Write("Press any key to close this window . . .");
        try { Console.ReadKey(true); } catch (InvalidOperationException) { }
        return code;
    }
}
