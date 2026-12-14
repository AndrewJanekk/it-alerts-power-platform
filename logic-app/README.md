# Logic App: alert-ingest

Consumption plan, region West Europe.

## Flow

1. Trigger: When an HTTP request is received
   Request Body JSON Schema: paste request-schema.json
2. Action: SharePoint, Create item
   Site: https://<tenant>-my.sharepoint.com/personal/<user>
   List: Alerts
   Title = title, Device = device, Severity Value = severity, Status Value = new, Message = message
3. Condition: severity is equal to high
   True: Office 365 Outlook, Send an email (V2) to yourself
4. Response: status 200

## Export

After building, open Logic app code view and save the JSON here as workflow.json.
Remove the trigger URL and any sig= key before committing.
