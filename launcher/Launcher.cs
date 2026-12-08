using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

internal sealed class ChatHost
{
    private readonly JavaScriptSerializer json = new JavaScriptSerializer();
    private readonly string root = AppDomain.CurrentDomain.BaseDirectory;
    private readonly Queue<string> errors = new Queue<string>();
    private Process app, backend;
    internal string Url { get; private set; }
    internal bool StartedApp { get { return app != null; } }
    internal bool StartedBackend { get { return backend != null; } }

    internal ChatHost()
    {
        if (!File.Exists(Path.Combine(root, "app.py")))
            throw new Exception("Keep tengerLoom.exe in the project folder next to app.py.");
        var config = json.Deserialize<Dictionary<string, object>>(File.ReadAllText(Path.Combine(root, "config.json")));
        int port = Convert.ToInt32(config["port"]);
        if (port < 1 || port > 65535) throw new Exception("Invalid port in config.json.");
        Url = "http://127.0.0.1:" + port;
    }

    private Dictionary<string, object> Get(string url, string token)
    {
        var request = (HttpWebRequest)WebRequest.Create(url);
        request.Proxy = null;
        request.AllowAutoRedirect = false;
        request.Timeout = 1000;
        request.ReadWriteTimeout = 1000;
        if (token != null) request.Headers["X-Local-Token"] = token;
        using (var response = request.GetResponse())
        using (var reader = new StreamReader(response.GetResponseStream()))
            return json.Deserialize<Dictionary<string, object>>(reader.ReadToEnd());
    }

    internal bool ChatReady()
    {
        try
        {
            string token = (string)Get(Url + "/api/session", null)["token"];
            var state = Get(Url + "/api/state", token);
            return state.ContainsKey("config") && state.ContainsKey("data_dir");
        }
        catch { return false; }
    }

    private bool BackendReady()
    {
        try { return Get("http://127.0.0.1:11434/api/tags", null).ContainsKey("models"); }
        catch { return false; }
    }

    private string FindPython()
    {
        var candidates = new List<string>();
        candidates.Add(Path.Combine(root, ".venv", "Scripts", "python.exe"));
        foreach (string directory in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(';'))
        {
            if (directory.Length > 0 && directory.IndexOf("WindowsApps", StringComparison.OrdinalIgnoreCase) < 0)
                candidates.Add(Path.Combine(directory.Trim('"'), "python.exe"));
        }
        candidates.Add(@"C:\msys64\ucrt64\bin\python.exe");
        candidates.Add(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Microsoft", "WindowsApps", "python.exe"));
        foreach (string candidate in candidates)
            if (File.Exists(candidate)) return candidate;
        throw new Exception("Python is missing. Install Python 3.11 or newer, or create .venv in this folder.");
    }

    private Process StartProcess(string executable, string arguments)
    {
        var info = new ProcessStartInfo(executable, arguments);
        info.WorkingDirectory = root;
        info.UseShellExecute = false;
        info.CreateNoWindow = true;
        info.RedirectStandardOutput = true;
        info.RedirectStandardError = true;
        info.EnvironmentVariables["OLLAMA_NO_CLOUD"] = "1";
        info.EnvironmentVariables["OLLAMA_HOST"] = "127.0.0.1:11434";
        info.EnvironmentVariables["OLLAMA_NUM_PARALLEL"] = "1";
        info.EnvironmentVariables["OLLAMA_MAX_LOADED_MODELS"] = "1";
        info.EnvironmentVariables["OLLAMA_FLASH_ATTENTION"] = "1";
        // Preserve an explicit operator override; otherwise app.py uses LocalAppData.
        var process = new Process { StartInfo = info };
        process.OutputDataReceived += delegate { };
        process.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs e)
        {
            if (String.IsNullOrEmpty(e.Data)) return;
            lock (errors) { errors.Enqueue(e.Data); while (errors.Count > 8) errors.Dequeue(); }
        };
        process.Start();
        process.BeginOutputReadLine();
        process.BeginErrorReadLine();
        return process;
    }

    private void WaitFor(Func<bool> ready, Process process, string name, CancellationToken cancel)
    {
        for (int attempt = 0; attempt < 90; attempt++)
        {
            cancel.ThrowIfCancellationRequested();
            if (process.HasExited)
            {
                string detail;
                lock (errors) detail = String.Join(Environment.NewLine, errors.ToArray());
                throw new Exception(name + " stopped during startup.\n" + detail);
            }
            if (ready()) return;
            if (cancel.WaitHandle.WaitOne(250)) cancel.ThrowIfCancellationRequested();
        }
        throw new Exception(name + " did not become ready. Check README.md for port conflicts and installation help.");
    }

    internal void Start(CancellationToken cancel, Action<string> status)
    {
        status("Checking the local chatbot...");
        bool existingChat = ChatReady();
        cancel.ThrowIfCancellationRequested();
        if (!BackendReady())
        {
            string ollama = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "Ollama", "ollama.exe");
            if (!File.Exists(ollama)) throw new Exception("Ollama is missing. Install it using the instructions in README.md.");
            status("Starting the local model server...");
            backend = StartProcess(ollama, "serve");
            WaitFor(BackendReady, backend, "Ollama", cancel);
        }
        if (existingChat) return; // Reuse a running chatbot without taking ownership.
        cancel.ThrowIfCancellationRequested();
        status("Starting your chat workspace...");
        app = StartProcess(FindPython(), "\"" + Path.Combine(root, "app.py") + "\"");
        WaitFor(ChatReady, app, "The chatbot", cancel);
    }

    private static void StopOwned(Process process)
    {
        if (process == null) return;
        try
        {
            if (process.HasExited) return;
            // Only the exact process launched here, plus its children (e.g. model runner).
            var info = new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, "taskkill.exe"), "/PID " + process.Id + " /T /F");
            info.UseShellExecute = false;
            info.CreateNoWindow = true;
            info.RedirectStandardOutput = true;
            info.RedirectStandardError = true;
            using (var killer = Process.Start(info))
            {
                killer.BeginOutputReadLine();
                killer.BeginErrorReadLine();
                killer.WaitForExit(5000);
            }
            if (!process.HasExited) process.Kill();
            process.WaitForExit(3000);
        }
        catch (InvalidOperationException) { }
        finally { process.Dispose(); }
    }

    internal void Stop()
    {
        try { StopOwned(app); }
        finally { app = null; try { StopOwned(backend); } finally { backend = null; } }
    }

    internal void OpenBrowser() { Process.Start(new ProcessStartInfo(Url) { UseShellExecute = true }); }
}

internal sealed class LauncherWindow : Form
{
    private readonly ChatHost host;
    private readonly Label status = new Label();
    private readonly Button open = new Button();
    private readonly CancellationTokenSource cancel = new CancellationTokenSource();
    private bool starting = true, closingRequested;

    internal LauncherWindow(ChatHost value)
    {
        host = value;
        Text = "tengerLoom";
        ClientSize = new Size(480, 215);
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        Font = new Font("Segoe UI", 10);
        status.SetBounds(24, 22, 432, 55);
        status.Text = "Starting...";
        var help = new Label { Text = "Keep this launcher open. Closing it stops the services it started. Existing services are left running.", AutoSize = false };
        help.SetBounds(24, 83, 432, 55);
        open.Text = "Open chat";
        open.SetBounds(24, 155, 150, 36);
        open.Enabled = false;
        open.Click += delegate { try { host.OpenBrowser(); } catch (Exception e) { MessageBox.Show(this, e.Message, Text); } };
        var stop = new Button { Text = "Stop and close" };
        stop.SetBounds(280, 155, 176, 36);
        stop.Click += delegate { Close(); };
        Controls.AddRange(new Control[] { status, help, open, stop });
    }

    protected override async void OnShown(EventArgs e)
    {
        base.OnShown(e);
        try
        {
            await Task.Run(() => host.Start(cancel.Token, text => BeginInvoke((Action)(() => status.Text = text))));
            if (!closingRequested)
            {
                status.Text = "Ready at " + host.Url;
                open.Enabled = true;
                try { host.OpenBrowser(); }
                catch (Exception error) { MessageBox.Show(this, "Chat is ready. Open " + host.Url + " manually.\n" + error.Message, Text); }
            }
        }
        catch (OperationCanceledException) { }
        catch (Exception error)
        {
            host.Stop();
            status.Text = "Startup failed.";
            if (!closingRequested) MessageBox.Show(this, error.Message, "tengerLoom", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
        finally { starting = false; if (closingRequested) Close(); }
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        closingRequested = true;
        cancel.Cancel();
        if (starting) { e.Cancel = true; status.Text = "Stopping..."; }
        else host.Stop();
        base.OnFormClosing(e);
    }
}

internal static class Program
{
    [STAThread]
    private static int Main(string[] args)
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        string report = args.Length > 1 && args[0] == "--self-test" ? Path.GetFullPath(args[1]) : null;
        bool selfTest = args.Length > 0 && args[0] == "--self-test";
        bool first;
        using (var mutex = new Mutex(true, "Local\\LocalResearchChatLauncher", out first))
        {
            if (!first)
            {
                if (!selfTest) MessageBox.Show("The chat launcher is already running. Use its Open chat button.", "tengerLoom");
                return 2;
            }
            ChatHost host = null;
            var result = new Dictionary<string, object>();
            int exit = 0;
            try
            {
                host = new ChatHost();
                if (selfTest)
                {
                    host.Start(CancellationToken.None, delegate { });
                    result["ready"] = host.ChatReady();
                    result["started_application"] = host.StartedApp;
                    result["started_backend"] = host.StartedBackend;
                    result["url"] = host.Url;
                }
                else Application.Run(new LauncherWindow(host));
            }
            catch (Exception error)
            {
                exit = 1;
                result["error"] = error.ToString();
                if (!selfTest) MessageBox.Show(error.Message, "tengerLoom", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            finally
            {
                if (host != null) host.Stop();
                if (selfTest && report != null) File.WriteAllText(report, new JavaScriptSerializer().Serialize(result));
                mutex.ReleaseMutex();
            }
            return exit;
        }
    }
}
