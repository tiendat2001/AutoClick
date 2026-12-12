using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class AutoClickLauncher
{
    [STAThread]
    private static void Main()
    {
        string folder = AppDomain.CurrentDomain.BaseDirectory;
        string script = Path.Combine(folder, "main.py");
        if (!File.Exists(script))
        {
            MessageBox.Show("Hãy đặt AutoClick.exe cùng thư mục với main.py.", "AutoClick");
            return;
        }

        foreach (string program in new[] { "pyw.exe", "pythonw.exe", "py.exe", "python.exe" })
        {
            var start = new ProcessStartInfo(program, "\"" + script + "\"")
            {
                WorkingDirectory = folder,
                UseShellExecute = false,
                CreateNoWindow = true
            };
            try
            {
                using (Process process = Process.Start(start))
                {
                    if (process.WaitForExit(700) && process.ExitCode != 0)
                        continue;
                }
                return;
            }
            catch (Win32Exception error)
            {
                if (error.NativeErrorCode == 2 || error.NativeErrorCode == 3)
                    continue;
                MessageBox.Show(error.Message, "AutoClick");
                return;
            }
        }
        MessageBox.Show("Chưa mở được main.py. Hãy kiểm tra Python 3 và Tkinter bằng lệnh py main.py.", "AutoClick");
    }
}
