"""Interpret Mistral actions for a straight-conductor route."""
import json
import math
import urllib.error
import urllib.request

MODEL='mistral-small-2603'
ENDPOINT='https://api.mistral.ai/v1/chat/completions'
SYSTEM=('You help with a conductor editor. You can change the selected straight block length and the shared conductor diameter and centre height above the ground plane. '
        'Use update_design for one or more requested changes. Change only values explicitly requested, using the supplied current values for relative changes. '
        'Convert block length to metres, diameter and centre height to millimetres. If units, intended property, or target are unclear, ask a short clarification and make no changes. '
        'Height means distance from plane to conductor centre; do not assume that a requested clearance is centre height. '
        'Diameter and height apply to the entire route, not a single block. You can append one or more straight blocks in order, remove one block, and count blocks. '
        'Use add_straight for one block or add_straights for multiple blocks, listing every length in the order requested; use 0.2 m for a block when no length is given. Use remove_block with the 1-based position, interpreting first, second, last and selected from the supplied route. '
        'Use count_blocks for a count. Ask for clarification if the target is unclear or does not exist. Never remove the only block. '
        'Use prior conversation to understand replies such as yes, but use the latest route state for all actions. Do not claim a change unless it was reported as completed. '
        'For a request to add multiple blocks use a single add_straights call; do not omit any requested blocks. For mixed unsupported actions, explain the limitation without changing anything. '
        'Do not add bends or run simulations. Length must be 0.01 to 1000 m in increments of 0.01 m. Diameter and centre height must be positive, with height greater than radius.')
TOOLS=[{'type':'function','function':{'name':'update_design',
       'description':'Change one or more explicitly requested properties. Length is for the selected block; diameter and centre height apply to the entire route.',
       'parameters':{'type':'object','properties':{
           'length_m':{'type':'number','description':'Selected straight block length in metres.'},
           'diameter_mm':{'type':'number','description':'Conductor diameter in millimetres.'},
           'height_mm':{'type':'number','description':'Distance in millimetres from ground plane to conductor centre.'}},
           'additionalProperties':False}}},
       {'type':'function','function':{'name':'add_straight','description':'Append one straight block to the end of the route.',
        'parameters':{'type':'object','properties':{'length_m':{'type':'number','description':'Length in metres; use 0.2 when no length is specified.'}},'required':['length_m'],'additionalProperties':False}}},
       {'type':'function','function':{'name':'add_straights','description':'Append multiple straight blocks in order.',
        'parameters':{'type':'object','properties':{'lengths_m':{'type':'array','items':{'type':'number'},'minItems':1,'maxItems':100,'description':'Lengths in metres, in the requested order.'}},'required':['lengths_m'],'additionalProperties':False}}},
       {'type':'function','function':{'name':'remove_block','description':'Remove exactly one block by its 1-based position.',
        'parameters':{'type':'object','properties':{'block_number':{'type':'integer','description':'Block position, starting at 1.'}},'required':['block_number'],'additionalProperties':False}}},
       {'type':'function','function':{'name':'count_blocks','description':'Report the number of blocks in the route.',
        'parameters':{'type':'object','properties':{},'additionalProperties':False}}}]




def interpret_response(response):
    """Validate the model's proposed action; it has no direct access to app state."""
    try:
        msg=response['choices'][0]['message']
        calls=msg.get('tool_calls') or []
        if calls:
            if len(calls)>1:
                if len(calls)>100 or any(call['function']['name']!='add_straight' for call in calls):
                    raise ValueError('The assistant proposed unsupported combined actions. No changes made.')
                values=[interpret_response({'choices':[{'message':{'tool_calls':[call]}}]})['length_m'] for call in calls]
                return {'action':'add_straights','lengths_m':values}
            if calls[0]['function']['name'] not in ('update_design', 'set_selected_straight_length', 'add_straight', 'add_straights', 'remove_block', 'count_blocks'):
                raise ValueError('The assistant proposed an unsupported action.')
            name=calls[0]['function']['name']
            args=calls[0]['function']['arguments']
            args=json.loads(args) if isinstance(args,str) else args
            if name=='add_straights':
                if not isinstance(args,dict) or set(args)!={'lengths_m'} or not isinstance(args['lengths_m'],list) or not 1<=len(args['lengths_m'])<=100:
                    raise ValueError('Provide between 1 and 100 straight block lengths.')
                lengths=[]
                for value in args['lengths_m']:
                    if (isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value)
                            or not .01<=value<=1000 or abs(value*100-round(value*100))>1e-8):
                        raise ValueError('Each block length must be 0.01-1000 m in 10 mm increments. No changes made.')
                    lengths.append(float(value))
                return {'action':'add_straights','lengths_m':lengths}
            if name=='count_blocks':
                if args != {}:
                    raise ValueError('The assistant returned invalid parameters.')
                return {'action':'count_blocks'}
            if name=='remove_block':
                if not isinstance(args,dict) or set(args)!={'block_number'} or type(args['block_number']) is not int or args['block_number']<1:
                    raise ValueError('The assistant returned an invalid block number.')
                return {'action':'remove_block','block_number':args['block_number']}
            allowed={'length_m','diameter_mm','height_mm'} if name=='update_design' else {'length_m'}
            if not isinstance(args,dict) or not args or not set(args)<=allowed:
                raise ValueError('The assistant returned invalid parameters.')
            values={}
            for field,value in args.items():
                if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<=0:
                    raise ValueError('The assistant returned invalid parameters.')
                values[field]=float(value)
            if 'length_m' in values:
                length=values['length_m']
                if not .01<=length<=1000 or abs(length*100-round(length*100))>1e-8:
                    raise ValueError('Length must be 0.01-1000 m in 10 mm increments.')
            if 'diameter_mm' in values and values['diameter_mm']<.01:
                raise ValueError('Diameter must be at least 0.01 mm.')
            if 'height_mm' in values and values['height_mm']<.1:
                raise ValueError('Centre height must be at least 0.1 mm.')
            if name=='add_straight':
                return {'action':'add_straight','length_m':values['length_m']}
            if name=='set_selected_straight_length':
                return {'action':'set_length','length_m':values['length_m']}
            return {'action':'update_design','values':values}
        content=msg.get('content')
        if not isinstance(content,str) or not content.strip():
            return {'action':'message','message':'Please specify a length and unit for the selected straight block.'}
        return {'action':'message','message':content.strip()[:500]}
    except (KeyError,IndexError,TypeError,json.JSONDecodeError) as exc:
        raise ValueError('The assistant response could not be understood.') from exc


def ask(key, message, current_length, diameter_mm=None, height_mm=None, blocks=None, selected_block=None, history=None):
    if not isinstance(key,str) or not key.strip() or len(key)>512 or '\n' in key or '\r' in key:
        raise ValueError('Enter your Mistral API key.')
    if not isinstance(message,str) or not message.strip() or len(message)>1000:
        raise ValueError('Enter a request of up to 1000 characters.')
    if isinstance(current_length,bool) or not isinstance(current_length,(int,float)) or not math.isfinite(current_length) or not .01<=current_length<=1000:
        raise ValueError('Select a straight block with a valid current length.')
    for value in (diameter_mm, height_mm):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<=0:
            raise ValueError('Enter a valid conductor diameter and centre height.')
    if not isinstance(blocks,list) or not blocks or len(blocks)>1000 or any(
            isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not .01<=v<=1000
            for v in blocks):
        raise ValueError('Route has invalid block lengths.')
    if type(selected_block) is not int or not 1<=selected_block<=len(blocks) or blocks[selected_block-1]!=current_length:
        raise ValueError('Select a valid straight block.')
    if history is None:
        history=[]
    if not isinstance(history,list) or len(history)>8 or len(history)%2:
        raise ValueError('Invalid conversation history.')
    for i,entry in enumerate(history):
        if (not isinstance(entry,dict) or set(entry)!={'role','content'} or
                entry['role'] != ('user' if i%2==0 else 'assistant') or
                not isinstance(entry['content'],str) or not entry['content'].strip() or len(entry['content'])>1000):
            raise ValueError('Invalid conversation history.')
    if sum(len(entry['content']) for entry in history)>6000:
        raise ValueError('Conversation history is too long.')
    context=(f'Current route: Block lengths in order (metres): {json.dumps(blocks)}. '
             f'Selected block number: {selected_block}. Shared conductor diameter: {diameter_mm:g} mm. '
             f'Shared conductor centre height: {height_mm:g} mm.')
    payload={'model':MODEL,'temperature':0,'max_tokens':300,'tools':TOOLS,'tool_choice':'auto',
             'messages':[{'role':'system','content':SYSTEM}, *history,
                         {'role':'user','content':f'{context} User request: {message.strip()}'}]}
    req=urllib.request.Request(ENDPOINT,data=json.dumps(payload).encode('utf-8'),
         headers={'Authorization':'Bearer '+key.strip(),'Content-Type':'application/json'},method='POST')
    try:
        with urllib.request.urlopen(req,timeout=30) as resp:
            raw=resp.read(100000)
        return interpret_response(json.loads(raw))
    except urllib.error.HTTPError as exc:
        if exc.code == 402:
            raise RuntimeError('Mistral billing blocked the request (HTTP 402). Check your API plan, prepaid credits, and spending limits in Mistral Admin.') from exc
        if exc.code == 401:
            raise RuntimeError('Mistral rejected the API key (HTTP 401). Check that the key is correct and active.') from exc
        raise RuntimeError(f'Mistral request failed (HTTP {exc.code}). Check the key and account.') from exc
    except (urllib.error.URLError,TimeoutError,OSError) as exc:
        raise RuntimeError('Could not connect to Mistral. Check internet access and try again.') from exc
    except (UnicodeError,json.JSONDecodeError) as exc:
        raise RuntimeError('Mistral returned an unreadable response.') from exc
