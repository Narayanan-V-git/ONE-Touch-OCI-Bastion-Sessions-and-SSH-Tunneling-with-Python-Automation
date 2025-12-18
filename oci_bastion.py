import oci
import time
import json
import sys
from datetime import datetime

def get_bastion_client(config,index):
    client = oci.bastion.BastionClient(oci.config.from_file(config["accounts"][index]["oc_profile_config_path"],config["accounts"][index]["oci_profile"]))
    return client

def create_bastion_session(config,index = 0):
    with open(config["accounts"][index]["public_key"], "r") as key_file:
        public_key_content = key_file.read().strip()
    delay=config["delay_in_seconds"]
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    session_name=config["accounts"][index]["session_name_prefix"]+timestamp
    bastion_client = get_bastion_client(config,index)
   
    target_resource_details = oci.bastion.models.CreatePortForwardingSessionTargetResourceDetails(
        session_type="PORT_FORWARDING",
        target_resource_port=config["accounts"][index]["port"],
        target_resource_private_ip_address=config["accounts"][index]["private_ip"]
    )
    
    key_details = oci.bastion.models.PublicKeyDetails(public_key_content=public_key_content)
    create_session_details = oci.bastion.models.CreateSessionDetails(
        bastion_id=config["accounts"][index]["bastion_id"],
        display_name=session_name,
        target_resource_details=target_resource_details,
        key_type="PUB",
        key_details=key_details,
        session_ttl_in_seconds=config["accounts"][index]["session_ttl_in_seconds"]
    )
    response = bastion_client.create_session(create_session_details)
    session_id = response.data.id
    print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Bastion  created - ",session_id)
    print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Session activation in progress...")
    while True:
        session = bastion_client.get_session(session_id).data
        if session.lifecycle_state == "ACTIVE":
            config["accounts"][index]["bastion_session"]=session_id
            with open("bastion.json", "w") as f:
                json.dump(config, f, indent=4)
            print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - The session is active.")
            return session_id
        elif session.lifecycle_state in ["FAILED", "CANCELED", "DELETED"]:
            raise Exception(f"Session failed with state: {session.lifecycle_state}")
        time.sleep(delay)

def is_session_active(session_id,config,index = 0):
    try:
        bastion_client = get_bastion_client(config,index)
        session=bastion_client.get_session(session_id).data
        print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Existing session state ",session.lifecycle_state)
        if session.lifecycle_state == "ACTIVE":
            return True
        return False
    except:
        return False




        

if __name__ == "__main__":
    with open("bastion.json") as f:
        config = json.load(f)
    session_id = create_bastion_session(config,0)
    print(session_id)  
    #print(is_session_active(config["accounts"][0]["bastion_session"],config,0))
