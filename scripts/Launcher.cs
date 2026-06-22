// Tiny portable launcher for Transcriber Whisper Modern.
// Compiled by install.bat (csc /target:winexe) into Launcher.exe at the app root.
// Starts the app with pythonw (no console window), preferring the bundled
// standalone runtime and falling back to a venv. Errors are written to
// launcher_error.log next to the executable.
using System;
using System.Diagnostics;
using System.IO;

class Launcher
{
    static void Main()
    {
        string dir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
        string[] candidates =
        {
            Path.Combine(dir, "runtime", "python", "pythonw.exe"),
            Path.Combine(dir, "runtime", "venv", "Scripts", "pythonw.exe"),
        };

        try
        {
            string pyw = null;
            foreach (string c in candidates)
            {
                if (File.Exists(c)) { pyw = c; break; }
            }
            if (pyw == null)
            {
                File.WriteAllText(Path.Combine(dir, "launcher_error.log"),
                    "No Python runtime found. Run scripts\\install.bat first.");
                return;
            }

            ProcessStartInfo psi = new ProcessStartInfo();
            psi.FileName = pyw;
            psi.Arguments = "-m app.main";
            psi.WorkingDirectory = dir;     // so 'app' package is importable
            psi.UseShellExecute = false;
            Process.Start(psi);
        }
        catch (Exception ex)
        {
            File.WriteAllText(Path.Combine(dir, "launcher_error.log"), ex.ToString());
        }
    }
}
