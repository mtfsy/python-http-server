import socket, os, urllib.request, json, subprocess, logging
from datetime import datetime, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from dataclasses import dataclass

# 1. Added Logging Configuration
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

@dataclass
class env_vars:
    """
    Stores global environment configurations such as the 
    application name and authentication token.
    """
    AppName: str
    Token: str

    @classmethod
    def update(cls, AppData: list[str]):
        # Updates class-level attributes with new application data
        cls.AppName = AppData.AppName
        cls.Token = AppData.Token

@dataclass
class resp_request:
    """
    A standardized wrapper for API responses, 
    separating the payload (Data) from potential error messages.
    """
    Data: any
    Err: str

@dataclass
class hostname_request:
    """
    Handles a list of hostnames, used for endpoint  
    processing host .
    """
    Host: list[str]

    @classmethod
    def update(cls, Host: list[str]):
        cls.Host = Host

@dataclass
class machine_data:
    """
    Represents metadata for a specific virtual machine or container instance.
    Includes state information and networking details.
    """
    ID: str
    Name: str
    Image: str
    CreatedAt: str
    Region: str
    PrivateIP: str
    State: str

    @classmethod
    def from_dict(cls, data: dict):
        """
        Factory method to instantiate the class from a JSON/Dictionary 
        response, safely handling nested configuration keys.
        """
        return cls(
            ID=data.get("id"),
            Name=data.get("name"),
            Image=data.get("config", {}).get("image"),
            # Assumes format_date_time is defined elsewhere in your script
            CreatedAt=format_date_time(data.get("created_at")),
            Region=data.get("region"),
            PrivateIP=data.get("private_ip"),
            State=data.get("state")
        )

def format_date_time(StringDate: str): 
    """
    Cleans and converts an ISO 8601 date string into a user-friendly format.
    Example: '2023-10-27T10:00:00Z' becomes '2023-10-27 10:00:00'
    """
    # Remove leading brackets if present (defensive cleaning)
    RawDate = StringDate.lstrip("<")
    
    # Replace 'Z' (Zulu time) with a +00:00 offset so Python's fromisoformat can parse it
    ReplacedDate = datetime.fromisoformat(RawDate.replace('Z', '+00:00'))
    
    # Return a formatted string without the 'T' and timezone offset
    return ReplacedDate.strftime("%Y-%m-%d %H:%M:%S")

class MachineDataHandler(BaseHTTPRequestHandler):
    """
    Custom request handler that defines how the server responds 
    when someone visits the page (GET request).
    """
    def do_GET(self):

        #Health Check endpoint
        if self.path == '/health':
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
            return
        
        try:
            # 1. Fetch and process your data
            # Calls the logic to fetch machine data from the Fly API 
            # and converts that data into an HTML-compatible format.
            DataApps = get_fly_machine_data(env_vars, hostname_request.Host)
            ParsedContent = response_parser(DataApps)

            # 2. Construct the HTML body
            # This is the 'skeleton' of the webpage shown in the browser.
            response_body = f"""
            <html>
                <head><meta charset="UTF-8"></head>
                <body>
                    <h1>This is Data Of Your Machines</h1>
                    {ParsedContent}
                </body>
            </html>
            """

            # 3. Send HTTP Headers
            # Tells the browser that the request was successful (200 OK)
            self.send_response(200)
            
            # Defines the content type as HTML so the browser renders it correctly
            self.send_header("Content-Type", "text/html; charset=utf-8")
            
            # Convert the string body to bytes (UTF-8) to measure the exact size
            encoded_body = response_body.encode("utf-8")
            self.send_header("Content-Length", str(len(encoded_body)))
            
            # Signals the end of the header section
            self.end_headers()

            # 4. Write the body to the stream
            # Sends the actual HTML content to the user's browser
            self.wfile.write(encoded_body)

        except Exception as e:
            # If any step above fails, return a 500 error to the browser
            logging.error(f"Request failed: {e}")
            self.send_error(500, f"Internal Server Error: {e}")

class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    """
    A multi-threaded version of the HTTP server.
    By inheriting from ThreadingMixIn, the server spawns a new thread 
    for every incoming request, preventing one slow request from 
    blocking others.
    """
    # This allows the server to restart immediately without waiting 
    # for the OS to release the port (prevents 'Address already in use' errors).
    allow_reuse_address = True

def start_http_server(Address='0.0.0.0', Port=8080):
    """
    Initializes and launches the web server.
    '0.0.0.0' makes the server accessible from any network interface.
    """
    
    server_address = (Address, Port)
    
    # Initialize the server with the specific address and our custom handler
    server = ThreadedHTTPServer(server_address, MachineDataHandler)

    #Informative Startup Message
    logging.info(f"APP active at http://{Address}:{Port}")
    logging.info(f"Health check at http://{Address}:{Port}/health")
    
    try:
        # Puts the server into an infinite loop to listen for requests
        server.serve_forever()
    except KeyboardInterrupt:
        # Gracefully handle Ctrl+C to shut down the server without crashing
        logging.info("\nServer stopping...")
        server.server_close()

def send_request_terminal(HostName: str, AppSets: env_vars) -> resp_request:
    """
    System-level method to fetch data using the 'wget' command-line tool.
    Useful as a fallback or if the environment has specific proxy/certificate needs.
    """
    # Define the terminal command as a list to prevent shell injection vulnerabilities
    command = [
        "wget", "-S",           # -S: Print server responses
        "-O", "-",              # -O -: Direct output to stdout instead of a file
        f"--header=Authorization: Bearer {AppSets.Token}",
        f"--header=Content-Type: application/json",
        f"{HostName}/v1/apps/{AppSets.AppName}/machines"
    ]

    try:
        # Executes the system command and captures the output
        # Includes a 10-second timeout to prevent the script from hanging forever
        result = subprocess.run(
            command, 
            capture_output=True, 
            text=True, 
            timeout=10
        )

        # Check if wget finished successfully (return code 0)
        if result.returncode == 0:
            # Wrap the parsed JSON in our custom resp_request dataclass
            return resp_request(json.loads(result.stdout), None)
        else:
            # If wget failed, pass the error message back to the caller
            return resp_request(None, str(result.stderr))

    except subprocess.TimeoutExpired as e:
        # Specific handling for when the command takes too long
        if e.stdout:
            return resp_request(None, str(e.stdout.decode))
    except Exception as e:
        # Catch-all for other execution errors (e.g., wget not installed)
        return resp_request(None, f"An unexpected error occurred: {e}")

def get_fly_machine_data(AppSets: env_vars, HostName: hostname_request) -> resp_request:
    """
    Orchestrates the data fetching process. It attempts to connect to a list 
    of potential hostnames until one successfully returns machine data.
    """
    # Identifies the required fields based on the machine_data dataclass definition
    allowed_keys = machine_data.__annotations__.keys()
    
    # Initialize as empty to handle cases where all hosts fail
    AppDataMachines = []

    # Loop through all available hostnames (failover logic)
    for Host in HostName.Host:
        logging.info(f"check on {Host}")
        
        # Attempt to get data using the terminal-based wget method
        DataMachines = send_request_terminal(Host, AppSets)
        
        # If no error occurred, process the JSON data into a list of machine_data objects
        if DataMachines.Err == None:
            # List comprehension: converts each raw dictionary item into a class instance
            AppDataMachines = [machine_data.from_dict(item) for item in DataMachines.Data]
            # Success! Break the loop so we don't keep checking other hosts
            break

    # If the loop finished and AppDataMachines is still empty, report a total failure
    if not AppDataMachines:
        return resp_request(None, "Failed to fetch on all host")
    
    # Return the list of processed machine objects
    return resp_request(AppDataMachines, None)

def response_parser(Data: resp_request) -> str:
    """
    Converts Python objects into HTML 'Description Lists' (<dl>) 
    so the data can be rendered visually in a web browser.
    """
    ResponseData = ""

    # Basic safety check: if there is no data, return an empty string
    if not Data or not Data.Data:
        return ResponseData

    # Iterate through each machine object in the result set
    for machine in Data.Data:
        # Construct an HTML Description List for the current machine
        # <dt> is the term (label), <dd> is the description (the actual data)
        ResponseContent = f"""
        <dl>
            <dt>Machine ID</dt>
            <dd>{machine.ID}</dd>
            
            <dt>Machine Name</dt>
            <dd>{machine.Name}</dd>
            
            <dt>Image</dt>
            <dd>{machine.Image}</dd>
            
            <dt>Created At</dt>
            <dd>{machine.CreatedAt}</dd>
            
            <dt>Region</dt>
            <dd>{machine.Region}</dd>
            
            <dt>Private IP</dt>
            <dd>{machine.PrivateIP}</dd>
            
            <dt>State</dt>
            <dd>{machine.State}</dd>
        </dl>
        <hr>""" # Added a horizontal rule for visual separation between machines
        
        # Append this machine's HTML block to the final response string
        ResponseData += ResponseContent
        
    return ResponseData

if __name__ == "__main__":
    """
    The 'Main' block: This code only runs if the script is executed directly, 
    not if it's imported as a module in another file.
    """
    
    # 1. Configuration Setup
    # Pulls sensitive data (App Name and API Token) from the system's Environment Variables.
    # This is a security best practice to avoid hardcoding secrets in the source code.
    AppSet = env_vars(os.getenv("APP_NAME"), os.getenv("API_TOKEN"))
    env_vars.update(AppSet)

    # 2. Validation Check
    # Ensures the program has the required credentials before trying to start.
    if not AppSet.AppName:
        logging.info("App name has not been set")
    
    if not AppSet.Token:
        logging.info("Token has not been set")
    else:
        # Confirms to the user that the configuration was loaded successfully.
        logging.info(f"Data for App: {AppSet.AppName} and token has been set, preparing to start")

    # 3. Endpoint Definition
    # Sets up a list of hostnames to try. 
    # It prioritizes the internal private network (_api.internal) 
    # and falls back to the public internet address (api.machines.dev).
    HostNames = hostname_request(["http://_api.internal:4280", "https://api.machines.dev"])
    hostname_request.update(HostNames)

    # 4. Execution
    # Starts the multi-threaded HTTP server.
    # By default, this will now sit and wait for incoming web requests on port 8080.
    start_http_server()