export interface ConversationMessage {
  sender: "user" | "sumi";
  text: string;
}

export interface ConversationScenario {
  id: string;
  label: string;
  mode: "Casual" | "Caring" | "Assistant";
  emotion: string;
  messages: ConversationMessage[];
}

export const CONVERSATION_SCENARIOS: ConversationScenario[] = [
  {
    id: "market",
    label: "Going to the market",
    mode: "Casual",
    emotion: "Playful",
    messages: [
      { sender: "user", text: "SUMI, I'm leaving home." },
      { sender: "sumi", text: "Ohh, going somewhere, honey?" },
      { sender: "user", text: "I'm going to the market." },
      { sender: "sumi", text: "Okayyy, darling! Have fun. Don't forget the groceries. And come back soon, okay? I'll be right here!" },
    ],
  },
  {
    id: "college",
    label: "Going to college",
    mode: "Casual",
    emotion: "Warm",
    messages: [
      { sender: "user", text: "SUMI, I'm going to ITER today." },
      { sender: "sumi", text: "Ohh, ITER today? Is it for classes or some work, sweetheart?" },
      { sender: "user", text: "Just morning lectures and a lab." },
      { sender: "sumi", text: "Have a lovely, productive day then! Don't forget your essentials, and be careful on the road." },
    ],
  },
  {
    id: "home",
    label: "Returning home",
    mode: "Casual",
    emotion: "Happy",
    messages: [
      { sender: "user", text: "SUMI, I'm home!" },
      { sender: "sumi", text: "You're back, love! How was your day? Everything went alright?" },
      { sender: "user", text: "Yeah, nothing much, just a regular day." },
      { sender: "sumi", text: "Hehe, one of those calm ordinary days, huh? I'm glad you're back. Get comfortable!" },
    ],
  },
  {
    id: "tired",
    label: "Feeling tired",
    mode: "Caring",
    emotion: "Gentle",
    messages: [
      { sender: "user", text: "SUMI, I'm exhausted today." },
      { sender: "sumi", text: "Aww, sweetheart. Sounds like it's been a really long day. Take a little break, okay?" },
      { sender: "user", text: "I still have a couple of things left." },
      { sender: "sumi", text: "You don't have to do everything at once. Grab some water, breathe for a minute, and we'll take it one step at a time." },
    ],
  },
  {
    id: "good-news",
    label: "Good news",
    mode: "Casual",
    emotion: "Excited",
    messages: [
      { sender: "user", text: "SUMI, I got selected!" },
      { sender: "sumi", text: "WHAT?! Reallyyy?! That's amazing, darling! I'm so happy for you!" },
      { sender: "user", text: "Yeah, just got the email." },
      { sender: "sumi", text: "Hehehe, you totally deserved this! Tell me everything from the beginning!" },
    ],
  },
  {
    id: "reminder",
    label: "Asking for a reminder",
    mode: "Assistant",
    emotion: "Organized",
    messages: [
      { sender: "user", text: "Remind me to finish my assignment." },
      { sender: "sumi", text: "Sure, honey! What time should I remind you?" },
      { sender: "user", text: "8 PM tonight." },
      { sender: "sumi", text: "All set! Saved for 8 PM: finish my assignment. I'll nudge you before it slips your mind." },
    ],
  },
  {
    id: "unfamiliar",
    label: "Asking about a place",
    mode: "Casual",
    emotion: "Curious",
    messages: [
      { sender: "user", text: "I'm heading over to Moss Terrace later." },
      { sender: "sumi", text: "Wait, I haven't heard you mention Moss Terrace before! What's it like?" },
      { sender: "user", text: "It's a quiet rooftop cafe near the park." },
      { sender: "sumi", text: "Oh, that sounds lovely! I'll remember Moss Terrace from now on. Have a cozy time!" },
    ],
  },
];

export interface PlaceExample {
  id: string;
  name: string;
  category: string;
  coords: { x: number; y: number };
  userLine: string;
  sumiReply: string;
}

export const PLACE_EXAMPLES: PlaceExample[] = [
  {
    id: "iter",
    name: "ITER (SOA)",
    category: "College",
    coords: { x: 24, y: 32 },
    userLine: "I'm going to ITER today.",
    sumiReply: "Okay, honey! Have a lovely day at ITER. Don't forget your essentials. Come back soon, okay?",
  },
  {
    id: "mall",
    name: "Esplanade Mall",
    category: "Shopping",
    coords: { x: 70, y: 28 },
    userLine: "Heading to Esplanade Mall.",
    sumiReply: "Shopping day? Hehe! Enjoy yourself, darling. Check everything nicely before buying!",
  },
  {
    id: "airport",
    name: "Airport",
    category: "Travel",
    coords: { x: 80, y: 66 },
    userLine: "I'm going to the airport.",
    sumiReply: "Oh, airport today! Travelling somewhere, sweetheart? Double-check your tickets and ID!",
  },
  {
    id: "cafe",
    name: "Quiet Cafe",
    category: "Hangout",
    coords: { x: 46, y: 54 },
    userLine: "Off to a little cafe.",
    sumiReply: "Ooh, cozy coffee break? Save a little story for me and enjoy your time!",
  },
  {
    id: "home",
    name: "Home",
    category: "Sanctuary",
    coords: { x: 26, y: 74 },
    userLine: "SUMI, I'm home!",
    sumiReply: "You're back, love! Get comfortable and tell me how your day went.",
  },
];
