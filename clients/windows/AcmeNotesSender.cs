// Acme Notes Sender for Windows: signs in to a running Acme Notes server and sends a note into one of your notebooks.
// A deliberately small desktop client, so a test can go from a native app to the website (check the note arrived).
// Build: build.cmd (uses the C# compiler that ships with Windows' .NET Framework 4; nothing to install).
// C# 5 only (that compiler's language version): no string interpolation, no ?. operator.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Drawing;
using System.Net;
using System.Net.Http;
using System.Text;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

namespace AcmeNotes
{
    class Notebook
    {
        public int Id;
        public string Name;
        public override string ToString() { return Name; }
    }

    class SenderForm : Form
    {
        readonly TextBox server = new TextBox();
        readonly TextBox email = new TextBox();
        readonly TextBox password = new TextBox();
        readonly Button signIn = new Button();
        readonly ComboBox notebook = new ComboBox();
        readonly TextBox title = new TextBox();
        readonly TextBox text = new TextBox();
        readonly Button send = new Button();
        // A borderless read-only TextBox, not a Label: UI Automation reads its text through the Value pattern, so a
        // test can check the status (a Label with an AccessibleName exposes only that name).
        readonly TextBox status = new TextBox();
        readonly CookieContainer cookies = new CookieContainer();
        readonly HttpClient http;
        readonly JavaScriptSerializer json = new JavaScriptSerializer();

        public SenderForm()
        {
            http = new HttpClient(new HttpClientHandler { CookieContainer = cookies, UseCookies = true });
            Text = "Acme Notes Sender";
            Width = 480;
            Height = 430;
            StartPosition = FormStartPosition.CenterScreen;
            Font = new Font("Segoe UI", 9.5f);

            int y = 16;
            AddRow("Server", server, ref y);
            server.Text = "http://127.0.0.1:8765";
            AddRow("Email", email, ref y);
            AddRow("Password", password, ref y);
            password.UseSystemPasswordChar = true;
            signIn.Text = "Sign in";
            signIn.AccessibleName = "Sign in";
            signIn.SetBounds(110, y, 120, 30);
            signIn.Click += async (s, e) => await SignIn();
            Controls.Add(signIn);
            AcceptButton = signIn;
            y += 44;

            AddRow("Notebook", notebook, ref y);
            notebook.DropDownStyle = ComboBoxStyle.DropDownList;
            AddRow("Title", title, ref y);
            AddRow("Text", text, ref y);
            text.Multiline = true;
            text.Height = 60;
            y += 34;
            send.Text = "Send note";
            send.AccessibleName = "Send note";
            send.Enabled = false;
            send.SetBounds(110, y, 120, 30);
            send.Click += async (s, e) => await Send();
            Controls.Add(send);
            y += 44;

            status.AccessibleName = "Status";
            status.Text = "Not signed in";
            status.ReadOnly = true;
            status.BorderStyle = BorderStyle.None;
            status.BackColor = BackColor;
            status.TabStop = false;
            status.Multiline = true;
            status.SetBounds(16, y, 430, 40);
            Controls.Add(status);
        }

        void AddRow(string name, Control control, ref int y)
        {
            var label = new Label { Text = name, AutoSize = true };
            label.SetBounds(16, y + 4, 90, 24);
            control.AccessibleName = name;
            control.SetBounds(110, y, 330, 26);
            Controls.Add(label);
            Controls.Add(control);
            y += 36;
        }

        async Task<Dictionary<string, object>> Call(HttpMethod method, string path, object body)
        {
            var request = new HttpRequestMessage(method, server.Text.Trim().TrimEnd('/') + path);
            if (body != null)
                request.Content = new StringContent(json.Serialize(body), Encoding.UTF8, "application/json");
            var response = await http.SendAsync(request);
            string raw = await response.Content.ReadAsStringAsync();
            var data = string.IsNullOrEmpty(raw) ? new Dictionary<string, object>()
                                                 : json.Deserialize<Dictionary<string, object>>(raw);
            if (!response.IsSuccessStatusCode)
            {
                object message;
                throw new Exception(data.TryGetValue("error", out message) ? message.ToString()
                                                                         : "HTTP " + (int)response.StatusCode);
            }
            return data;
        }

        async Task SignIn()
        {
            status.Text = "Signing in...";
            signIn.Enabled = false;
            try
            {
                await Call(HttpMethod.Post, "/api/login",
                           new Dictionary<string, string> { { "email", email.Text }, { "password", password.Text } });
                var list = await Call(HttpMethod.Get, "/api/notebooks", null);
                notebook.Items.Clear();
                foreach (object item in (ArrayList)list["notebooks"])
                {
                    var nb = (Dictionary<string, object>)item;
                    notebook.Items.Add(new Notebook { Id = Convert.ToInt32(nb["id"]), Name = nb["name"].ToString() });
                }
                if (notebook.Items.Count > 0) notebook.SelectedIndex = 0;
                send.Enabled = true;
                status.Text = "Signed in as " + email.Text;
            }
            catch (Exception ex)
            {
                send.Enabled = false;
                status.Text = "Sign-in failed: " + ex.Message;
            }
            finally
            {
                signIn.Enabled = true;
            }
        }

        async Task Send()
        {
            var nb = notebook.SelectedItem as Notebook;
            if (nb == null) { status.Text = "Choose a notebook"; return; }
            if (title.Text.Trim().Length == 0) { status.Text = "A note needs a title"; return; }
            status.Text = "Sending...";
            try
            {
                await Call(HttpMethod.Post, "/api/notebooks/" + nb.Id + "/notes",
                           new Dictionary<string, string> { { "title", title.Text }, { "text", text.Text } });
                status.Text = "Sent \"" + title.Text + "\" to " + nb.Name;
                title.Clear();
                text.Clear();
            }
            catch (Exception ex)
            {
                status.Text = "Not sent: " + ex.Message;
            }
        }

        [STAThread]
        static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new SenderForm());
        }
    }
}
