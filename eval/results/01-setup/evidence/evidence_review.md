# 證據標註審查

對照每題的 span 和上下文，在 `evidence_draft.json` 確認或修改 span、群組、flags，
確認後把該題的 `confirmed` 改成 `true`。span 必須逐字取自參考稿，且在該集只出現一次。

檢查標準（spec 5.3），有問題就加 flag：

- `answer_not_in_transcript`：答案不在逐字稿裡（逐字稿沒有支持 human_answer 的內容）
- `answer_not_unique`：答案不唯一（逐字稿裡有其他同樣合理的答案）
- `ambiguous_wording`：題目措辭有歧義（可以合理理解成別的問題）

---

## q01（airbnb）

**題目：** When did Airbnb go public, what was the price per share

**human_answer：** December 9,2020 at $68 per share

**群組 0**
- `airbnb`：…ross bookings are down 39%. Unlike DoorDash yesterday where—what did we say? That for the first nine months, they’re up 300%.  Ben: Close to it.  David: For the year, Airbnb is down in growth by 39%. **They filed their S1, and then last night, on December 9, 2020, they priced the IPO at $68 a share and upraising $3.5 billion at a $47 billion market cap.**  Ben: Big, man. That Silver Lake investment at $18 billion just six, eight months ago looks like a genius move.  David: Indeed. What did we say? We said they priced at $68 a share. Got Yahoo Finance …

**flags：** （無）

---

## q02（airbnb）

**題目：** Why did Wimdu unlike Airbnb not take off?

**human_answer：** Wimdu gragmented the marketed focusing mostly on Europe unlike Airbnb whose market focus was both global and local 

**群組 0**
- `airbnb`：…er back to this time, the Samwer brothers and Rocket Internet in Germany would talk all of this new wave of post web 2.0 tech businesses from Silicon Valley, clone them, and roll them out in Europe.  **They did this with Airbnb with a company called Wimdu. This was existential because whether they realized it or not early on, unlike DoorDash food delivery, ride-sharing where it’s about winning each local market in hand-to-hand combat, Airbnb is a global network. You can’t fragment the market.** There is going to be one winner globally because when people travel, they travel globally. Especially Europeans and North Americans travel back and forth between Europe and North America. You need to…

**flags：** （無）

---

## q03（airbnb）

**題目：** Why does market fragmentation work for airline industry but could't work for Airbnb

**human_answer：** Even though both the airline industry and airbnb have a global geographical presence the airline operators working on a global scale have different requirements so do local and regional operators leading to different required infrastructure hence market fragmentation becomes important

**群組 0**
- `airbnb`：… and North America. You need to just have one platform. You can’t give up on Europe. Ben: It’s such a great point. Whoever wins that the global market is also going to trickle down win local markets. **It’s actually different from the airline industry, which also has a great cross geography network effect where you have these United and American Airlines.** American is a big international player at this point—Oneworld Alliances. But you still have room for these regional players because the product that’s necessary for those regional jets, it’s a whole …

**群組 1**
- `airbnb`：…the airline industry, which also has a great cross geography network effect where you have these United and American Airlines. American is a big international player at this point—Oneworld Alliances. **But you still have room for these regional players because the product that’s necessary for those regional jets, it’s a whole different set of infrastructure. That’s just not true with Airbnb.** Whoever was going to capture this short-term rentals market in a global way was also going to win in a local way. David: Yup. For a whole bunch of reasons, one of the reasons being just like you and …

**flags：** （無）

---

## q04（costco）

**題目：** How many hot dogs does Costco currently sell per year?

**human_answer：** 130 million

**群組 0**
- `costco`：…ey about what the actual costs are. I do know that they've gone through many, many iterations, in-housing, all the operations to try and keep their cost down. Ben: They actually make the hotdogs now. **They also sell 130 million of them per year.** David: Wow. Ben: That's not all in America. But if it were, that's a third of America going to Costco and getting a hot dog every year. There is this interesting question that has now been answered, …

**flags：** （無）

---

## q05（costco）

**題目：** What store was created as "the price club of hardware stores"?

**human_answer：** Home Depot

**群組 0**
- `costco`：…t it, and was looking for a second act.  Sol has him out to San Diego. He shows him the Price Club warehouse. He gives him the playbook and says, look, Bernie, you've got all this hardware expertise, **take the Price Club playbook, go kick their butt and open the Price Club of hardware stores. Bernie Marcus, of course, then goes home, turns around, and starts Home Depot.** Ben: Which we've heard from listeners 10 times that we need to do the Home Depot story at some point. I actually did not know Bernie Marcus's name or that he was the founder of Home Depot. I think no…

**flags：** （無）

---

## q06（costco）

**題目：** How long did it take for Costco to generate 1 billion dollars in revenue?

**human_answer：** Within 3 years

**群組 0**
- `costco`：…business at the prices in Price Club, but not great at execution. Why was Price Club not in Northern California, given that they started in Southern California? These are the mistakes that they made. **This new Costco under Jim hits a billion dollars in revenue in less than three years after getting started.** This is in the 80s. Ben: And $3 billion in less than six years, which is the first company ever to hit that milestone, too. David: It's wild. They go public in two plus years after founding. Ben: Yea…

**flags：** （無）

---

## q07（lvmh）

**題目：** What is the New Look?

**human_answer：** Look that celebrates life again after the WW2 created by Christian Dior house.

**群組 0**
- `lvmh`：…he League of Broke Husbands, protesting the extreme cost of these materials and of these fashions. But we can't overstate the cultural importance of this.  CR Fashion Book continues in this article, "**Beyond fashion, the new look reflected broader cultural sentiments and themes in the post war era, specifically by creating a look that was so unabashedly opulent, exaggerated, and exciting. Dior spoke to the universal desire to celebrate life again.**" It's not just culturally around the world. This is a financial smash hit home run as well. Two years later, by 1949, Dior fashions were literally 75% of Paris's fashion exports and 5% of the entire …

**flags：** （無）

---

## q08（lvmh）

**題目：** How much money did the Arnaut family offer to buy out the Boussac group?

**human_answer：** 15 million dollars bid

**群組 0**
- `lvmh`：…cash. The government's like, all right, $60 million to take a loss making thing off our hands, okay. David: Right, hemorrhaging cash, but doing well over $1 billion in revenue. This is a large asset. **The Arnault family puts up $15 million.** Lazard goes out and rounds up investors and I think invest some of their own balance sheet into this for the other $45 million. Amazingly, this 35-year-old, I don't want to say kid. If you're 35, you…

**flags：** （無）

**note：** 逐字稿說 Arnault 家族出資 1500 萬，其餘 4500 萬由 Lazard 募集；human_answer 稱為「bid」。

---

## q09（lvmh）

**題目：** What is American Crown Jewel?

**human_answer：** Tiffany and Co. brand

**群組 0**
- `lvmh`：…y's sat down with Pete Rozelle himself and sketched out over lunch the design of the trophy. Of course, they still make it to this day, they made the NBA's championship trophy, Major League Baseball. **Tiffany is American luxury, and the French conglomerate is coming in to buy it up. The guy who we, America, trained in the art of leveraged buyouts is coming and buying our crown jewel.** David: We're a big 10 country here. He can be an American anytime he wants. Ben: That's right. He posed with Trump in Texas to open a new Louis Vuitton factory there over the pandemic. David: That's …

**flags：** （無）

---

## q10（qualcomm）

**題目：** According to Information Theory, what is the importance of knowing what message your sender is trying to convey?

**human_answer：** The more closely the actual communication is to the expected message the 'noisier' the transmission medium can be and the less important gain is.

**群組 0**
- `qualcomm`：… message that you're trying to describe. When I say entropy, let's say, David, you're expecting me. You think there's a 99% chance that I'm coming to deliver the message to you, I just had breakfast. **If it's in a really loud, noisy room, and I'm sick, I'm coughing, and I tell you I just had breakfast, because you were expecting it, it's fine if it's in a really garbage medium. But if you have no idea what I'm about to tell you, and it could be everything from like, hey, you're fired to I just had breakfast, and you have no idea, we need to have that in a pretty pristine environment with really nice volume or gain on the signal.** That's sort of the high level concept of information theory, and more specifically, of Shannon-Hartley theorem describing the relationship between signal and medium. David: Yup. Super cool stuff. Whe…

**flags：** （無）

---

## q11（qualcomm）

**題目：** Compare the impact on Qualcomm between the two Jacobs.

**human_answer：** Erwin Jacobs was a genius and visionary who participated in the founding and skyrocketing growth of two company's.  Paul Jacobs while running a large and complex company, made some notable incorrect bets and overplayed the company's patent assets taking on an adversary situation with customers and countries.

**群組 0**
- `qualcomm`：…able to continue their same exact business model because all of the patents that would be required for 4G, LTE, and all that going forward, they own a lot of those too. David: Yeah. It's interesting. **The Paul Jacobs era of Qualcomm from 2005-2013, I think, 13 or 14? Somewhere, about a decade. I think it's very viewed at a very mixed light.** His big strategic initiative was getting Qualcomm into IoT. IoT didn't really become a thing, at least at that time. Ben: It's starting to work now. David: Yeah, it's starting to work now, but not in…

**群組 1**
- `qualcomm`：…ed t-shirt, value captured pioneer. Ben: Or what's the phrase that I use for Apple? Maximally extractive over their ecosystem. Qualcomm loses a lawsuit with Broadcom in 2009, has to pay $900 million. **In 2012, Paul Jacobs at the helm makes a really bad bet.** Maybe it's a good bet, but bad outcome on a reflective display technology called Mirasol. They spun up a $2 billion fab to make it. David: They actually made a fab? Ben: Yeah. There's ultimately zero…

**flags：** ambiguous_wording

**note：** 開放式比較題，答案是綜合整集的評價；逐字稿只零散提到 Paul 時期評價兩極、Mirasol 的失敗押注，Irwin 的「天才」評價沒有單一段落。

---

## q12（qualcomm）

**題目：** What is the Scandinavian connection to Qualcomm's early rise?

**human_answer：** Nokia was one of the key early customers for ChatGPT and is a Finnish company.  

**群組 0**
- `qualcomm`：…'re this still relatively small San Diego technology startup. They can't do all this stuff. They do start signing some partnerships with both base station infrastructure providers and handset makers. **They signed Nokia, big win, big European manufacturer as a partner.** But they realize, to do this whole solution, specifically, there are four parts to making a CDMA wireless network work. We've talked about all them, but just to enumerate them here. You need the core…

**flags：** answer_not_unique

**note：** human_answer 寫成「key early customers for ChatGPT」，應是筆誤；Nokia 是芬蘭公司，但瑞典的 Ericsson 也是斯堪地那維亞公司（TDMA 對手、後來買下 Qualcomm 基地台業務），答案不唯一。

---

## q13（amazon_web_services）

**題目：** When did AWS formed and who first head of AWS techincally?

**human_answer：** In 2002, total of 8 people attended the conference and announced to the world that launch of new division with in Amazon that is called Amazon Web service. Collin is tchnically becomes first head of AWS.

**群組 0**
- `amazon_web_services`：… of this team is to make amazon.com API's available to developers and "let them surprise us with what they build." That same year—this is Amazon; they move fast—they hold a conference for developers. **In 2002 a total of eight people attend the conference. They announced to the world the launch of this new division within Amazon that is called Amazon Web Services.** Ben: To your point here, this is not an important thing in the world yet. Amazon having a developer conference with eight people there, and you look at re:Invent now, I think it has 100,000 people wh…

**群組 1**
- `amazon_web_services`：… Collin goes on to do many things, including recently co-authoring the book, Working Backwards, which is a great book we used for a source in both this episode and the previous episode on amazon.com. **In 2002, Collin technically becomes the first head of AWS.** Ben: Wow, and it was just within Amazon Associates at this point, because the whole point in this origin story, the scope of the ambition of AWS, was to make available assets of amazon.com to our aff…

**flags：** （無）

---

## q14（amazon_web_services）

**題目：** What was the final words by Amazon CTO Werner Vogels in Quora Post in 2011?

**human_answer：** Wernwe Volgels wrote "The excess intrastructure capacity story is a myth. It was never a matter of selling excess capacity. Acutally, within two months after launch, AWS would have alreadyburned the excess amazon.com capacity.AWS was considered a business by itself with the expectation that it could even grow as big as amazon.com retail operation." 

**群組 0**
- `amazon_web_services`：…ave to put here, because it literally is from part of the horse's mouth itself, it comes from Werner Vogels' at the time AWS CTO now CTO of all of Amazon, who wrote flat out in a Quora post in 2011, "**The excess capacity story is a myth. It was never a matter of selling excess capacity. Actually, within two months after launch, AWS would have already burned through the excess amazon.com capacity.** Amazon Web Services was always considered a business by itself with the expectation that it could even grow as big as the amazon.com retail operation." Maybe. Ben: The other interesting thing to poin…

**群組 1**
- `amazon_web_services`：…"The excess capacity story is a myth. It was never a matter of selling excess capacity. Actually, within two months after launch, AWS would have already burned through the excess amazon.com capacity. **Amazon Web Services was always considered a business by itself with the expectation that it could even grow as big as the amazon.com retail operation.**" Maybe. Ben: The other interesting thing to point out is he doesn't give Amazon enough credit about their intentionality and strategy. David: It short sells Amazon. Ben: Yeah, they had this extra cap…

**flags：** （無）

---

## q15（amazoncom）

**題目：** What boots and jacket we often see Jeff Bezos in ?

**human_answer：** cowboy boots and a jacket

**群組 0**
- `amazoncom`：…ram for America. Ben: Man, it's so hard to do a podcast about Amazon and Jeff Bezos now because the company and Jeff as a person are a symbol for so many different things to so many different people. **Of course, I follow Jeff on Instagram and you see him in his cowboy boots with the Blue Origin rocket.**  I remember when I first saw those before really understanding his past, I was like, that's disingenuous. Tech billionaire guy throws on his cowboy boots and heads to West Texas, and he's acting like…

**flags：** answer_not_in_transcript

**note：** 牛仔靴有，但逐字稿沒有提到 jacket；題目問 boots and jacket。

---

## q16（amazoncom）

**題目：** Where is Blue Origins operations are based in?

**human_answer：** Van Horn, Texas

**群組 0**
- `amazoncom`：…e, that's disingenuous. Tech billionaire guy throws on his cowboy boots and heads to West Texas, and he's acting like I'm one of the locals, but that’s what he grew up doing on the farm. David: Yeah. **The ranch in Van Horn, Texas where the old Blue Origins operations are based.** That's why it's in West Texas. Ben: And there's a lot of space, a pretty good place to launch rockets. David: There is literally space to launch. When Jeff's a teenager in high school, Exxon moves hi…

**flags：** （無）

---

## q17（amazoncom）

**題目：** Which was one of the first free email services?

**human_answer：** Juno was one of the first free email services.

**群組 0**
- `amazoncom`：…more sense over the Internet. Ben: Yeah, I totally agree. They also started Juno which became reasonably successful. I remember seeing commercials and getting CDs for it. That was early email. David: **Juno was one of the first free email services on the web.** Then, they merged with NetZero and became an ISP and an email provider. It was started by Jeff and David within D. E. Shaw, both of these. That's what they're doing during these years. I think Jeff's…

**flags：** （無）

---

## q18（visa）

**題目：** When was the summit that eventually lead to the creation of Visa?

**human_answer：** Summit was held in October 1968 between Bank of America and its licensees.

**群組 0**
- `visa`：…couple of years internally to B of A in California, now it's going across state lines. This had never been a problem before—the merchant banks versus the consumer banks, the issuing banks, et cetera. **All of these tensions come to a head in October 1968 when the licensees, all the franchisees of Bank of America, all these other banks across the country, demand a summit.** They need to air their grievances with the parent with Bank of America. This is untenable, we can't operate like this, we got to fix this. B of A says, okay, fine. We'll all get together in Columbus,…

**flags：** （無）

---

## q19（visa）

**題目：** What is Visa's net income margin and is there a company with a better margin?

**human_answer：** Visa's net income margin is 50%. No, there is not a known company with a better margin

**群組 0**
- `visa`：… margins, what is their gross margin? Because is it SaaS level good at 75%–85%? Their gross margins are 98%. There are no variable costs in this business. There are no cost of goods sold. It's crazy. **I think with 50% net income margins, this is literally the most profitable large-scale company in the world. I don't know of any other businesses of this size or even 5 or 10 times smaller that have over a 50% net income margin, including MasterCard, which is 43%.** Just to throw some numbers out for people that are not looking at financial statements all the time, Microsoft, 34% net income margins. Microsoft sells software, they ship bits. Apple, 25%. They have…

**flags：** （無）

---

## q20（visa）

**題目：** Visa is the global sponsor of what?

**human_answer：** Visa is the global sponsor of The Olympics

**群組 0**
- `visa`：…m around the world that are going to the Olympics, the only payment card provider accepted there is Visa.  They're training all these people that are going to the Olympics year after year after year. **It has now been 37 years that Visa is the exclusive payments global sponsor of the Olympics.** They're contracted through 2032, so it will be at least 46 years where Visa is the only card accepted at the Olympics. Ben: That's not that big of a deal, because there's not that many people that go…

**flags：** （無）

---

## q21（nintendos_origins）

**題目：** In 1976, Steve Jobs along with Steve Wozniak created the game, Breakout, for Atari and Nolan Bushnell. Three industries were born concurrent with the creation of this game. What where they?

**human_answer：** The home video game console business, the arcade video game business and the personal home computer business were born at that time. 

**群組 0**
- `nintendos_origins`：…is my favorite hidden Atari story, is that freaking Steve Jobs was the designer and the creator with Steve Wozniak of Breakout. David: Just like that, not one, not two, but three industries are born. **You've got the home video game console business with Magnavox and the Odyssey that Atari copied with Pong, you've got the arcade video game business that Atari is really entering here, it starts to take off faster than anything, and then you've got the personal home computer business that Steve and Woz started with Apple.** It all comes out of this one moment, which is incredible. Unlike today with games or any type of software, there is no app store out there. It turns out that distribution is a critical element to bui…

**flags：** （無）

---

## q22（nintendos_origins）

**題目：** What does Nintendo mean?

**human_answer：** It means either "Leave luck to heaven" or "The temple of free hanafuda." "Leave luck to heaven" is the more common answer.

**群組 0**
- `nintendos_origins`：…was an opportunity to get out of the boring cement business, and enter the playing card business. He sets up a new company. He names it Nintendo. The name of Nintendo is actually a multiple entendre. **The kanji characters, Nin, Ten, and Do, can be interpreted as leave luck to heaven, which of course, references luck in playing cards, maybe the entrepreneurial spirit of a new venture.** Ben: But definitely plays on the fact that they're a gambling company. David: That's what I was going to say. Specifically, the character Ten at the time was a clear reference to the mythical spirit,…

**flags：** （無）

**note：** 「The temple of free hanafuda」不在逐字稿；human_answer 也說 leave luck to heaven 是較常見的答案，所以不加 flag。

---

## q23（nintendos_origins）

**題目：** What was a key strength of Hiroshi Yamauchi? This is something that he was just good at. 

**human_answer：** Hiroshi Yamauchi was very good at spotting games that consumers would love to play. 

**群組 0**
- `nintendos_origins`：…g over to 1959 when Disney comes in. Flash forward down in 1970. Yokoi comes up with this telescoping fake hand basically as a gag. Hiroshi Yamauchi looks at it and he goes, that looks like a winner. **This guy's just so good at identifying things that consumers are going to love, so they market it as the Ultra Hand.** Truly, he made it as a gag around the office. They sell 1.2 million products of this Ultra Hand. They're all looking around and they're like, oh, we should become a novelty toy company, all out. That…

**flags：** （無）

---

## q24（renaissance_technologies）

**題目：** What are the 3 interrelated things that make Renaissance Technologies unique from other investment firms with similar commodities (smartest people with the best data and infrastructure), such as Citadel, DE Saw, Two Sigma, and Jane Street?

**human_answer：** The 3 interrelated things that make Renaissance Technologies unique are 1. one model that everyone collaborates on together, 2. a super small team where everyone knows each other and the financial impact anyone makes to the that one model is great to everyone 3. the LPGP model with very high carry performance fees that creates the right set of incentives for both new and old talent.

**群組 0**
- `renaissance_technologies`：…ax-advantaged, versus just doing, I’m the owner and I’m giving everyone arbitrary bonuses. David: And at the end of the day, I think these three pieces to me are the core of this tapestry of RenTech. **One model that everybody collaborates on together. A super small team where we all know each other, and the financial impact that any of us make to that one model is great to all of us.  Three, this LP-GP model with very high carry performance fees, that creates the right set of incentives both for new talent on the way in and old talent on the way out.** Ben: I think that’s right. There are a few other parts of the story that we skipped along the way because there was no real good place to put them in. But these are objectively fascinating historical…

**flags：** （無）

---

## q25（renaissance_technologies）

**題目：** What series of philosophical arguments presented by an ancient Greek philosopher does Jim Simons, the founder of Renaissance Technologies, learn about as a 4-year-old that sparks his interest in math?

**human_answer：** Zeno's paradoxes

**群組 0**
- `renaissance_technologies`：…t the difference between those two things. David: Yes. Very, very important. What he means when he says he has no interest in business, it’s because from a pretty young age, he gets really into math. **Legend has it when Jim is four years old, he stumbles into one of Zeno’s famous paradoxes from ancient Greek times.** Ben: Yup. This is great. The basic gist of Zeno’s paradoxes, if you are always taking a quantity and dividing it by two, you will never hit zero. You’ll asymptotically approach zero, but you will nev…

**flags：** （無）

---

## q26（renaissance_technologies）

**題目：** In the year 2000, when the tech bubble bursts and the market is down big, what was the Medallion Fund's % gross returns?

**human_answer：** 128% gross returns

**群組 0**
- `renaissance_technologies`：…ananas. Ben: They grow the fund from $1.9 billion to $3.8 billion of assets under management. Again, purely by investing gains, not by getting any new investors the year the tech bubble burst. David: **While the whole rest of the market is down big time, Medallion is up 128% gross on the year.** This becomes a theme. High volatility is when Medallion really shines. Ben: And here you go, uncorrelated. They have their final stamp of approval right here of not only are we a money printing machi…

**flags：** （無）

---

## q27（spacex）

**題目：** who was the first rocket engine engineer in spacex

**human_answer：** Tom Mueller

**群組 0**
- `spacex`：… now a company—is that he's seen all these costs bloat in the industry. He thinks they can do much better and he realized, the hard part about launching things into space is the engine of the rocket. **He has the best rocket engine engineer in the world, Tom Mueller, working for him.** They're going to build their engine completely in-house. The initial idea is they're going to go to third party suppliers, come out with any folks, get all the rest of the stuff together, and work wi…

**flags：** （無）

---

## q28（spacex）

**題目：** can you tell me total number of people working in Spacex

**human_answer：** 7000

**群組 0**
- `spacex`：…eating rocket engines.   David: And operating those rockets.  Ben: Right. That's the other thing. They are the operator of the final product.  David: Yeah. They vertically-integrate everything.  Ben: **It's obviously a 7000 person company now but it is just shocking how many core competencies they need to be excellent at.**   David: Yeah. So, what's the business model for all this? What's the target market? Elon comes from this internet industry, PayPal, [...] new markets, lots of demand, highly rapidly growing markets,…

**flags：** （無）

---

## q29（spacex）

**題目：** What is the cost of rocket travel based on the materials?

**human_answer：** 0.02

**群組 0**
- `spacex`：… it is. David and I have 20 or 30 different sources that are in the show notes. I'm going to go and read more about this. I want to say this was originally from a SpaceX engineer but to point it out, **if you calculate the cost of goods sold for aerospace-grade aluminum alloys, plus some titanium, copper, and carbon fiber on the open commodities market, it's about 2% of what rockets cost.** I want to plant that seed because the question in your mind throughout all of these should be why is this expensive?   Obviously, this is expensive. It's almost unfathomably expensive. Whenever you h…

**flags：** （無）

**note：** 題目措辭不清（cost of rocket travel），但逐字稿只有這一個「材料成本約 2%」的說法。

---

## q30（spacex）

**題目：** what is the idea about mars oasis

**human_answer：** the idea behind a Mars Oasis is that they're going to buy a rocket, and they're going to put a plant on it, and they're also going to put a robot on it, and they're going to shoot this rocket to mars

**群組 0**
- `spacex`：…o. There's no agenda, but he lets it be known to all of them that he's got some resources. He's a dot-com-rich guy and he wants to make a gesture. What could be done on the order of $10–$20 million.  **They start to coalesce the group on this idea of building a “Mars Oasis” and the idea behind a Mars Oasis is that they're going to buy a rocket, and they're going to put a plant on it, and they're also going to put a robot on it, and they're going to shoot this rocket to mars.** I can't remember if the Mars Rover had landed at this point. I think so.  Ben: The lander that I remember was a really big deal that I think found ice.  David: I remember that.  Ben: The Mars Phoenix…

**flags：** （無）

---

## q31（spacex）

**題目：** What was Elon Musk‘s initial investment in SpaceX?

**human_answer：** Approx 100 MN

**群組 0**
- `spacex`：…here ever again. I'm not taking on any outside investors. I'm putting my entire fortune into this. I will fund it all myself. It's mine. The super interesting thing, Ben, as we're texting about this, **all told over the life of SpaceX, I think Elon has only put in about $100 million into the company** versus Bezos' Blue Origin puts in $1 billion a year and many other people that have entered into the space industry just became money pets.  Ben: Let's plant that seed because yes, SpaceX is very rev…

**flags：** （無）

**note：** 逐字稿是 Elon 在 SpaceX 一生累計投入約 1 億，不是「initial」投資。

---

## q32（arena_show_part_ii_brooks_running_with_ceo_jim_weber）

**題目：** How is Jim Weber's strategic focus influence the revitalization of Brooks Running?

**human_answer：** His leadership is pivotal in transforming Brooks Running from a struggling company into a leading shoe brand company. His focus on the running segment and prioritizing performance and technology in their products, helped Brooks steered towards the leading market  with sustainable growth and profitability.

**群組 0**
- `arena_show_part_ii_brooks_running_with_ceo_jim_weber`：… year. That business had been around for 90 years and it sold all sorts of products at every price point, to frankly, a pretty random set of consumers in every category, not just running.  Enter Jim. **Jim came in and vet the company exclusively on serving active runners as a segment, and he cut all other business lines.** Over the last 20 years, he's grown the business to over a billion dollars in revenue, a billion with a B, and well over a billion, is thriving, and thrived even through the pandemic.  Along the way, …

**群組 1**
- `arena_show_part_ii_brooks_running_with_ceo_jim_weber`：…ock 'n' Roll marathon. That has never occurred to me. Jim: We still hope, Ben. I think it really what it relates to. This is, I think, what Brooks got before any other brand. We are sweating product. **I think we invest more in R&D in a focused running metrics manner than any other company.** We don't have as much money as many of them still, but it's so focused on the clinical work we do and the materials work we do. We engineer materials just for the motion of running, and all the engin…

**flags：** ambiguous_wording

**note：** 開放式「how」題，human_answer 是概括性的總結，judge 難以判定哪些細節必須答到。

---

## q33（arena_show_part_ii_brooks_running_with_ceo_jim_weber）

**題目：** How did Brooks Running approach to market segmentation give it a competitive advantage?

**human_answer：** It gained competitive advantage by strategically focusing on the needs of dedicated runners. This dedicated focus allowed the company to develop highly specialized products that meet the specific needs of the customers, which built a strong brand loyalty and solid reputation in the running community. 

**群組 0**
- `arena_show_part_ii_brooks_running_with_ceo_jim_weber`：… year. That business had been around for 90 years and it sold all sorts of products at every price point, to frankly, a pretty random set of consumers in every category, not just running.  Enter Jim. **Jim came in and vet the company exclusively on serving active runners as a segment, and he cut all other business lines.** Over the last 20 years, he's grown the business to over a billion dollars in revenue, a billion with a B, and well over a billion, is thriving, and thrived even through the pandemic.  Along the way, …

**群組 1**
- `arena_show_part_ii_brooks_running_with_ceo_jim_weber`：…any that's dominated by platforms—one really, really fabulous platform—so we've navigated that. We're building a really cool brand with lots of runway yet for growth, and it's a great business, too.  **I wanted to tell that story because if you're not a runner, we haven't marketed to you. I mean, we are so focused. Every nickel has gone to people that are putting one foot in front of another but the story continues, and I wanted to tell it.**  Ben: That's great. David and I got to read an advanced copy of it and then I actually just listened to the audiobook when it dropped earlier this week that you actually narrated, which is very fun t…

**flags：** （無）

---

## q34（qualcomm）

**題目：** What was the patent Heddy developed? Was it publicly available?

**human_answer：** Hedy teams up with her new Hollywood neighbor, a music composer named George Antheil.  With her ideas and his musical prowess, they developed a concept that they patent. They get issued a confidential patent that stays confidential for decades in the US military

**群組 0**
- `qualcomm`：…the weapon. David: Totally. Hedy teams up with her new Hollywood neighbor, a music composer named George Antheil—bear with us here, I promise this is getting to Qualcomm—who is a film music composer. **With her ideas and his musical prowess, they developed a concept that they patent. They get issued a confidential patent that stays confidential for decades in the US military.** Ben: By the way, this, I believe, did not become declassified until 1981. That's how long it was buried inside the US government. David: It was issued in 1942, so four decades that this history was c…

**flags：** （無）

---

## q35（qualcomm）

**題目：** Why were patents developed by Heddy had 88 frequency hops ?

**human_answer：** There were 88 frequency hops in their technical description of the patent because there are 88 keys on a piano. They took two player piano scrolls that had the same basically song, and they mapped each note to a new frequency. They put the same player piano in the same scroll on the receiver that they did on the transmitter, and they pressed play on the player piano song at the same time so it would know exactly where to hop around.

**群組 0**
- `qualcomm`：… player piano in the same scroll on the receiver that they did on the transmitter, and they pressed play on the player piano song at the same time so it would know exactly where to hop around. David: **There were 88 frequency hops in their technical description of the patent because there are 88 keys on a piano.** I guess, literally, you wouldn't be dropping ENIAC from the sky, you'd be dropping a piano from the sky to make this happen. Ben: Yes, like in a cartoon. David: Totally. Okay. That is the origin that…

**flags：** （無）

---

## q36（qualcomm）

**題目：** What was the role of Trump administration on the takeover of Broadcomm over Qualcomm and why the decision was made?

**human_answer：** The Trump administration got involved in the deal and said it would be a national security concern and block the hostile takeover deal. Qualcomm had great relationships with the US government and always have since the early days in being a government contractor.

**群組 0**
- `qualcomm`：…hostile takeover at a $117 billion valuation. Interestingly, it was financed by $106 billion of debt. That company, for the rest of its life, that would basically just be Qualcomm servicing the debt. **Interestingly, the Trump administration got involved and said it would be a national security concern and block the deal.** While that may have been true for the reason that the Singapore-based Broadcom was sort of joined at the hip with Huawei— David: They did a lot of business with Huawei. Ben: This, I think, ends up be…

**群組 1**
- `qualcomm`：…eason that the Singapore-based Broadcom was sort of joined at the hip with Huawei— David: They did a lot of business with Huawei. Ben: This, I think, ends up being a big win for Qualcomm's lobbyists. **I think they had great relationships with the US government and always have since the early days in being a government contractor.** A lot of people that we talked to or at least that I talked to, viewed this as Qualcomm being able to call in a favor and say, this is a national security concern, don't you think? David: We're calli…

**flags：** （無）

---

## q37（porsche_with_doug_demuro）

**題目：** what is one decision Porsche made to improve business that went against industry norm?

**human_answer：** cancel all other car models except the 911

**群組 0**
- `porsche_with_doug_demuro`：… operations for whatever cars you can sell is pretty important. He's like the Tim Cook of Porsche here. He gets promoted to CEO. When he does, speaking of Apple, he pull the Steve Jobs return moment. **He cuts the product lines down to just the 911. This is the right thing that needed to be done, but it's also crazy.** He kills the 944, 968, he kills the 928. He takes everything back down to just the 911. Analysts, people like car magazines ask him, what's your strategy for an entry level Porsche? He says, Porsche'…

**flags：** answer_not_unique

**note：** 題目問「one decision」，Wiedeking 同時期還有精實生產等其他違反業界常規的決策，其他合理答案可能被判錯。

---

## q38（porsche_with_doug_demuro）

**題目：** What city owns 20% of volkswagen and why

**human_answer：** Lower Saxony, as a method to get the company off the ground

**群組 0**
- `porsche_with_doug_demuro`：…k there also might have been a technical reason, which is, even though this new Volkswagen was reconstituted as a company, it's only shareholders at this point in time who were the German government. **So both the national West German state and the state of Lower Saxony within West Germany, which still to this day holds 20% of Volkswagen, which is crazy.** They would IPO Volkswagen (I believe) in 1960 or 1961. Even though it was a company, it was a German national company to operate in other states, other countries in Europe. They probably needed third…

**flags：** （無）

**note：** 題目說 city，實際是 Lower Saxony 州；「為什麼」的部分逐字稿是戰後由政府持有重建。

---

## q39（doordash）

**題目：** What's Startup Garage at Stanford's GSB?

**human_answer：** A class at GSB to build and launch a startup company

**群組 0**
- `doordash`：… legendary class at GSB. It's co-taught with GSB and the design school, the d.school. It's interdisciplinary as a two-quarter class. You apply as a fully-formed team to go build a product or service. **The idea was you're going to build the company and actually launch a company as part of this class.** There were four Stanford students, two from GSB, two undergrad computer science students who had applied to the Design Garage class that fall and entered. Andy Fang and Stanley Tang were the two unde…

**flags：** （無）

---

## q40（doordash）

**題目：** Who is the owner of the shop that ispired the idea behind the doordash app?

**human_answer：** Chloe

**群組 0**
- `doordash`：… track the customers, where they came from. They could market to them more effectively.  They're doing these design interviews, and famously as the story goes—and by all counts, this is actually true—**they sit down with a woman named Chloe who owned the Chantal Guillon Macaron Shop in Downtown Palo Alto.**  I don't know if we ever frequented that, but it was probably too expensive for the broke students at the time. It's serving the VCs in Palo Alto not the students and the startup founders.  They sat …

**flags：** （無）

---

## q41（doordash）

**題目：** Where was the first customer of paloaltodelivery.com working at? what was he doing at Stanford?

**human_answer：** Leafly, the marijuana company;
A Visiting Author

**群組 0**
- `doordash`：…they interview. They want to know like, how did you hear about us, what's going on, why'd you order this?  It turns out, it was this guy named Bruce Barcott who lives on Bainbridge Island in Seattle. **He works for Leafly, the marijuana company.** He had written a book called Weed the People about legalizing marijuana. He was a visiting author at Stanford and he was staying—I don't know if it was on Stanford housing or something—over on Alpine…

**群組 1**
- `doordash`：…ut, it was this guy named Bruce Barcott who lives on Bainbridge Island in Seattle. He works for Leafly, the marijuana company. He had written a book called Weed the People about legalizing marijuana. **He was a visiting author at Stanford** and he was staying—I don't know if it was on Stanford housing or something—over on Alpine Road which is behind the Dish if you know the Stanford campus. Over there, you're pretty far from University …

**flags：** （無）

---

## q42（walmart）

**題目：** What seminar did Sam Walton enroll himself in in poughkeepsie New York

**human_answer：** IBM Computer Training Seminar 

**群組 0**
- `walmart`：…y that discounting disrupted everyone that came before in the variety store era, computer backend retailers were probably going to disrupt the classic retailers today who don't use computers.  David: **He goes up to Poughkeepsie, New York and enrolls himself as Chairman/CEO of Walmart in a seminar at IBM on how to use computing technology in business.** There's a great quote from a guy named Abe Marks who was President of the National Mass Retailers Institute and was also at that seminar.  He says, "Without the computer, Sam Walton could not have do…

**flags：** （無）

---

## q43（walmart）

**題目：** What Percentage of Rent to Sales did Sam Waltons first Ben Franklin cost

**human_answer：** 5%

**群組 0**
- `walmart`：…the stage for what was to come. He sets this goal, and then he gets there. This is not a realistic goal. He says, "Only after we closed the deal, of course, did I learn that the store was a real dog. **It had sales of about $72,000 a year, but its rent was 5 percent of sales—which I thought sounded fine at the time—but which, it turned out, was the highest rent anybody had ever heard of in the variety store business.** No one paid 5 percent of sales for rent. And it had a strong competitor—a Sterling Store which was another franchise across the street—whose excellent manager, John Dunham, was doing more than $150,0…

**flags：** （無）

---

## q44（walmart）

**題目：** How much top line revenue % did walmart see a year after their IPO 1972

**human_answer：** 77%

**群組 0**
- `walmart`：…rage. A lot of the research coverage they were getting was skeptical. It sounds a lot like Amazon's research coverage early days, as if this whole house of cards could fall apart at any given moment. **The next year, 1971, they did grow top line revenue, 77%.** Despite the Walmart that we know of today, they're a very slow growth company. I say that not to criticize them, but because we're often talking about pretty new tech companies on this show. But if w…

**flags：** （無）

**note：** 題目說 IPO 1972，逐字稿是 IPO 隔年 1971 成長 77%（IPO 在 1970）。數字相符，不加 flag。

---

## q45（nvidia_part_i_the_gpu_company_19932006）

**題目：** why did Nvidia use a startup Foundry emulation software to produce their chips at some point

**human_answer：** They were bankrupt and did not have any other option

**群組 0**
- `nvidia_part_i_the_gpu_company_19932006`：…'s Law and doing right up to the edge of what integrated circuit manufacturing techniques enable us to do. David: Yup. Everybody knows what this means. They got to ship faster than their competitors. **They also got to ship faster than their competitors because they're about to go bankrupt.** They draw up this plan. They're trying to thread the tightest needle possible here. They have to lay off 70% of the company, which they do. They go down to about 35 people. Everybody who's staying kn…
- `nvidia_part_i_the_gpu_company_19932006`：…remeditate the exponential curve of Moore's Law and prices coming down and design for things that are two, three, four generations beyond what we actually have available to hardware right now? David: **When all this goes down, the company has about nine months of runway left.** Literally anybody else, you pull the plug. It's over. Everything in the deck is stacked against you, like your F'd. I can't imagine sitting there dreaming up a way out of this. But Jensen, God, he's …

**flags：** （無）

---

## q46（nvidia_part_i_the_gpu_company_19932006）

**題目：** What did Nvidia call its first graphics card

**human_answer：** G-force 256

**群組 0**
- `nvidia_part_i_the_gpu_company_19932006`：…hich anybody who buys a graphics card knows. The NVIDIA GeForce is still the brand name they use for their gaming cards today and is probably one of the most respected brands in the gaming ecosystem. **It's because this card that they ship, the first GeForce in 1999—it's the GeForce 256—is so powerful.** It has 5X better graphics performance than anything else on the market. Ben: They call this the first GPU. Don't they say we're inventing the GPU? David: They call it a GPU. Before this, the term GPU…

**flags：** （無）

---

## q47（nvidia_part_i_the_gpu_company_19932006）

**題目：** Why did Jensen decide to write and send a letter through a physical address to Morris of TSMC

**human_answer：** Jensen could not get a hold of all the sales people because they had been ignoring him (Nvidia was not doing well at this point in time.

**群組 0**
- `nvidia_part_i_the_gpu_company_19932006`：…t customer, they've been tied at the hip forever—all came to be. After the RIVA 128 hits and has become a big success, Jensen writes a physical letter and addresses it to Morris Chang in Taiwan. Ben: **Because he can't get in touch through any of the salespeople. David: Exactly. They've all just been ignoring him, as well they should because they were a left-for-dead startup in a sea of startups.** The letter gets to Morris, he opens it, and he reads it in Taiwan. He does the most Morris Chang thing possible. He calls up Jensen on the phone right there. The phone rings as they tell the story in…

**flags：** （無）

---

## q48（peloton）

**題目：** What was Peloton original price

**human_answer：** $1,200.00 

**群組 0**
- `peloton`：…ategy is just more and more ways for people to experience it and want to buy one. David: Yeah, okay, so you mentioned the price, $2000 bike. I think they priced it like $1500 on Kickstarter, I think. **But then when they first tried to start selling these things, they priced it at $1200.** This is a fascinating little detail. Then they talked to some people about this, you're getting customer feedback.  What they realized was that for $1200 dollars, they're thinking like, hey, the stra…

**flags：** （無）

**note：** 逐字稿另提 Kickstarter 價約 $1500；「original price」可能被理解成 Kickstarter 價，但 human_answer 和逐字稿的「first tried to start selling」一致。

---

## q49（peloton）

**題目：** How much stock did John Foley had in Peloton in 2022

**human_answer：**  39.6%, so right around 40%, 

**群組 0**
- `peloton`：…led companies. Here's a quote from Matt Levine at Bloomberg, "Peloton has a dual-class structure in which the founders and some insiders have stock with 20 votes per share, and Foley has a lot of it; **according to Peloton’s proxy statement, he controls 39.6", so right around 40%, "of the voting power of Peloton's stock**, and his co-founders… own another 18%." David: There you go. That's over 50% of the voting power of the company right there. Ben: Right. Foley can't do it alone, but with certainly both of his other …

**flags：** （無）

---

## q50（the_nba）

**題目：** What percentage of NBA league revenue since 1983 has been contractually going to players?

**human_answer：** 50%

**群組 0**
- `the_nba`：…ent and in the salary cap. David: We already touched on one of them, which is the revenue sharing with the players. Within the collective bargaining agreement, every 5–10 years, it gets renegotiated. **But mostly since 1983, right around 50% of the revenue has been contractually going to players.** Bill Simmons or somebody should do a whole episode on how the salary cap works. Ben: But in principle, how does it work? David: In principle, there are caps on the amount that a team can pay in total…

**flags：** （無）

---

## q51（ethereum_with_packy_mccormick）

**題目：** What is the analogy in the Podcast for "Bitcoin is calculator, let's build a computer"?

**human_answer：** It's like someone handed you a Macintosh without Mac OS for it. What you said was, well, I'm going to start building Slack or I'm going to start building Chrome or Photoshop. Then somebody proposes to you, whoa, instead of just building Photoshop, build Mac OS.

**群組 0**
- `ethereum_with_packy_mccormick`：…hey're like, we're going to stay focused on what we're doing. That was probably a mistake. Ben: Let me just crystallize this even further, just because I keep thinking that it is a stretched analogy. **It's like someone handed you a Macintosh without Mac OS for it. What you said was, well, I'm going to start building Slack or I'm going to start building Chrome or Photoshop. Then somebody proposes to you, whoa, instead of just building Photoshop, build Mac OS.** Imagine the potential that we will unlock with that. We only have so many resources.   David: Yeah. There's this amazing email that's in The Infinite Machine that Camila cites from the founder of Mas…

**flags：** （無）

---

## q52（ethereum_with_packy_mccormick）

**題目：** What is the connection to Vitalik to the year 1994 and what was his parent's condition and Russia during the time?

**human_answer：** Vitalik was born in 1994. His parents were young and very unprepared. Russia at the time was in total shambles. The Soviet Union had collapsed a couple years before, there's hyperinflation like double digits per month inflation. People are losing everything. There's a depression, people are starving.

**群組 0**
- `ethereum_with_packy_mccormick`：…is in Toronto at this point. Okay, Vitalik, 17. He was born in Russia, in post-Soviet Russia to undergrad computer science students at Kolomna, which is right outside of Moscow. It's hard to imagine. **He was born in January 1994.** I've never been to Russia, but I hear January's pretty... Ben: I went to Russia in February and I can tell you it will freeze your face off from the cold. David: A whole new level. Probably makes Tor…

**群組 1**
- `ethereum_with_packy_mccormick`：… I can tell you it will freeze your face off from the cold. David: A whole new level. Probably makes Toronto look balmy and tropical. Ben: Southern Canada, may as well be the beach. David: It's 1994. **He's born to these two very young, very unprepared parents.** Not long after he was born, they would get divorced. Russia at the time was in total shambles. The Soviet Union had collapsed a couple years before, there's hyperinflation like double digits per mont…

**群組 2**
- `ethereum_with_packy_mccormick`：… balmy and tropical. Ben: Southern Canada, may as well be the beach. David: It's 1994. He's born to these two very young, very unprepared parents. Not long after he was born, they would get divorced. **Russia at the time was in total shambles. The Soviet Union had collapsed a couple years before, there's hyperinflation like double digits per month inflation.** People are losing everything. There's a depression, people are starving.  I didn't realize how bad this was. Life expectancy in Russia declined by over 10 years from the collapse of the Soviet Union …

**flags：** （無）

---

## q53（ethereum_with_packy_mccormick）

**題目：** What was argument before Vtalik's presentation in Miami?

**human_answer：** Argument between Gavin and Anthony, to include Gavin as co-founder

**群組 0**
- `ethereum_with_packy_mccormick`：…ding. He's looking around and he's like, dude, I'm the only one who actually knows how to build this thing here.  Ben: What are all these other people doing?  David: He starts getting a little salty. **He's like, guys, I should be a co-founder and I should be CTO, because what are you going to do without me? He and Anthony actually have a pretty big argument, supposedly at the house.** Everything's happening so fast and I think it's settled there. They're like, all right, well, let's just get to Vitalik’s presentation and watch this thing. We'll see what happens after that.  Finall…

**flags：** （無）

---

## q54（nvidia_part_ii_the_machine_learning_company_20062022）

**題目：** what was the worst stock price percentage down in a day for NVIDIA ?

**human_answer：** 80% in a day for Nvidia

**群組 0**
- `nvidia_part_ii_the_machine_learning_company_20062022`：…off the ball, of course, they did and the stock got hammered.  Ben: Because in anything that CUDA and powers is not yet a revenue driver and they've totally taken their eye off of gaming. David: Yes. **We said the high was around a $20 billion market cap. It drops 80%.** This isn't just the financial crisis. It's almost coy [...] for me thinking back on the financial crisis now and people freaking out the Dow, the S&P dropping 5% in a day and that's a Thursday these …

**flags：** answer_not_in_transcript

**note：** 逐字稿是 2008 年從約 200 億市值高點跌 80%，不是單日跌幅；題目和答案的「in a day」沒有依據。

---

## q55（nvidia_part_ii_the_machine_learning_company_20062022）

**題目：** In 2012, What is the  competition against imageNet Database and what was the error rate compared to others & who won the competition?

**human_answer：** Algorithm Competition, 15% error rate compared to others,  university of Toronto won the competition

**群組 0**
- `nvidia_part_ii_the_machine_learning_company_20062022`：…l Turk to build it. Then one of them, I'm not exactly sure if it was Fei-Fei or somebody else has the idea of, well, we've got this database, we want people to use it. Well, let's make a competition. **This is a very standard thing in computer science academia like, let's have a competition, an algorithm competition.** We'll do this annually. Anyone, any team can submit their algorithms against the ImageNet database, and they'll compete to see who can get the lowest error rate, the most percentage of the images cor…

**群組 1**
- `nvidia_part_ii_the_machine_learning_company_20062022`：…ion. It doesn't just win it by a little bit, it wins it by a lot. The way they measure this is the 100% of the images in the database, what percentage of them did you get wrong. It winds by over 10%. **I think it had a 15% error rate or something and the next.** Ben: All the best previous ones have been like 25 point something percent. David: Yes. Ben: This is like someone breaking the four-minute mile. Actually, in some ways, it's more impressive than the f…

**群組 2**
- `nvidia_part_ii_the_machine_learning_company_20062022`：… is the Sequoia chair. David: Yes, the Sequoia Capital Professor of Computer Science at Stanford. So cool. Why does she become the Sequoia Capital chair and what does all this have to do with NVIDIA? **Well, in the 2012 competition, a team from the University of Toronto submits an algorithm that wins the competition.** It doesn't just win it by a little bit, it wins it by a lot. The way they measure this is the 100% of the images in the database, what percentage of them did you get wrong. It winds by over 10%. I th…

**flags：** （無）

---

## q56（nvidia_part_ii_the_machine_learning_company_20062022）

**題目：** What is NVIDIA free cash flow in billions  every year? 

**human_answer：** NVIDIA generate $8 billion of free cash flow every year

**群組 0**
- `nvidia_part_ii_the_machine_learning_company_20062022`：…e. Fortunately, this NVIDIA story is not speculative in the way that an early stage startup is speculative. Even if you think it's overvalued, it is still a cash generative business. David: Yes. Ben: **They generate $8 billion of free cash flow every year.** I think they're sitting on $21 billion in cash because the last few years have been very cash generative very suddenly for them. The takeaway there is by any metric—price to sales, price earnings, al…

**flags：** （無）

---

## q57（nvidia_part_iii_the_dawn_of_the_ai_era_20222023）

**題目：** What is the difference between recurrent neural networks and convolutional neural networks?

**human_answer：** The state of the art had evolved and RNN is sequential and has very short context window.

**群組 0**
- `nvidia_part_iii_the_dawn_of_the_ai_era_20222023`：…I for Tesla and is actually now back at OpenAI, writes this seminal blog post called The Unreasonable Effectiveness of Neural Networks. David, I don’t think we’re going to go into it in this episode, **but note that recurrent neural networks are a little bit of a different thing than convolutional neural networks, which was the 2012 paper.** David: The state-of-the-art had evolved. Ben: Yes. And right around that same time, there is also a video that hits YouTube or a little bit later in 2016 that is actually on Nvidia’s channel, and has…

**群組 1**
- `nvidia_part_iii_the_dawn_of_the_ai_era_20222023`：…text to help the model understand how it should go about predicting that next word.  Backing up a little bit, let’s go back to the recurrent neural networks, the state of the art before Transformers. **They had this problem in addition to the fact that they were sequential rather than parallel. They also had a very short context window.**  You could do a next word predictor, but it wasn’t that useful because it didn’t know what you were saying more than a few words ago. By the time you’d get to the end of the paragraph, it would forge…

**flags：** ambiguous_wording

**note：** 題目問 RNN 和 CNN 的差異，但逐字稿只說兩者不同、沒有比較；human_answer 只描述 RNN。

---

## q58（nvidia_part_iii_the_dawn_of_the_ai_era_20222023）

**題目：** What did Jensen Huang say in the Stratechery interview in March 2023 about the year 2022?

**human_answer：** Jensen said that 2022 was a disappointing year, when Chat GPT was released.

**群組 0**
- `nvidia_part_iii_the_dawn_of_the_ai_era_20222023`：…h revenue was up 19%, quarter over quarter to $7.2 billion, which is great because remember, they had a terrible end of 2022 with the write-offs and crypto falling off a cliff and all that. Ben: Yes. **It’s amazing that in that Stratechery interview in March of 2023, Jensen said, last year was unquestionably a disappointing year. This is the year ChatGPT was released.** It is wild. The rollercoaster this company has been on. David: The timeframe is so compressed here. Ben: And part of that, of course, is Ethereum moving to proof of stake, the end of the crypto thing…

**flags：** （無）

---

## q59（nvidia_part_iii_the_dawn_of_the_ai_era_20222023）

**題目：** What is CUDA's most unique feature?

**human_answer：** CUDA has a unified interface which is incredibly flexible and well-supported by a huge community.

**群組 0**
- `nvidia_part_iii_the_dawn_of_the_ai_era_20222023`：… want to write in C++ and just rely on their compiler to make it run well on Nvidia hardware for you. Or you can write stuff in their native language and try to implement things yourself in CUDA C++. **The answer is it’s incredibly flexible, it is very well-supported, and there’s this huge community of people that are developing with you and building stuff for you to build on top of.**  If you look at the number of CUDA developers over time, it was released in 2006. It took four years to get the first hundred thousand people. Then by 2016, 13 years in, they got to a million develop…

**flags：** （無）

**note：** human_answer 的「unified interface」逐字稿沒有直接說，但 flexible / well-supported / community 三點都有。

---

## q60（bitcoin）

**題目：** Where did the issuance of the first banknotes originate?

**human_answer：** England

**群組 0**
- `bitcoin`：… was when banks started. They would take deposits, they would put out loans, they would do other services like money changing between regional currencies, transferring large sums of money, et cetera. **Then in England, in the late 1600s, that's when banks started issuing paper banknotes** so that people didn't have to carry around whatever metal the currency was denominated in—silver, gold, seashells, or whatever. It turned out, that was a pretty good idea. Ben: When you say that they…

**flags：** （無）

---

## q61（bitcoin）

**題目：** what happen on 2013 in relation to bitcoin 

**human_answer：** Ross Ulbricht was Arrested

**群組 0**
- `bitcoin`：… integrity. Depending on what moral authority you want to claim, the acts of least integrity guaranteed the future integrity of this financial system. David: Incredible. You can’t make this stuff up. **Finally, in October 2013, FBI agents conducted a sting raid. They arrest a man named Ross Ulbricht at the Glen Park Library in San Francisco.** This is like half a mile from my house. It’s like right down the street. I drive by it all the time. Glen Park is this beautiful little neighborhood in San Francisco. A total hidden gem, nobody knows…

**flags：** answer_not_unique

**note：** 題目只問 2013 年發生什麼；同年還有 Mt. Gox 崩潰、幣價漲到 $770 等，其他合理答案會被判錯。

---

## q62（bitcoin）

**題目：** does bitcoin have a higher appreciation per year as compared to gold?

**human_answer：** yes

_（沒有證據）_
**flags：** answer_not_in_transcript

**note：** 逐字稿沒有比較 Bitcoin 和黃金的年增值率；只提到 2013 年的漲幅和與黃金市值相當的價格目標。

---

## q63（bitcoin）

**題目：** how did Winklevoss brother changed the bitcoin market 

**human_answer：** They Investemented hiked up the bitcoin value and attracted traditional financial markets, increasing its legitimacy and accessibility

**群組 0**
- `bitcoin`：…—realized, holy crap, this is money with network effects. They go all-in on Bitcoin. They don't put the whole $300 million and that would have been the whole market cap of Bitcoin itself at the time. **But they started buying Bitcoin in the summer of 2012 at about $10 a bitcoin. They end up accumulating well over 100,000 bitcoins that cost them under $10 million.** It was 1% of all Bitcoin outstanding at the time. Totally incredible. They say, what if we build an exchange specifically for institutions like Coinbase to have retail? They start and fund an exchang…

**flags：** ambiguous_wording

**note：** 開放式題目；human_answer 的「吸引傳統金融、提高正當性」是詮釋，逐字稿描述的是他們大量買入。

---

## q64（berkshire_hathaway_part_i）

**題目：** In February 1967, Warren Buffet decide to transform Berkshire into an insurance company. How much time did it take for Warrne Buffet to work out on a deal?

**human_answer：** 15 minutes

**群組 0**
- `berkshire_hathaway_part_i`：…t to sell? He makes noises about it every now and then. Warren knows all this. In February 1967, he catches him in a dour mood. They were having lunch or something. It’s [...], Warren’s courting him. **They work out a deal in 15 minutes; 15 minutes or less to sell your company.** Warren is like, I'm going to buy this company for Berkshire, not the partnership. This is it. I'm going to transform Berkshire into an insurance company. He hammers out a one page deal at the price R…

**flags：** （無）

---

## q65（berkshire_hathaway_part_i）

**題目：** What is Warren Buffet net worth after working at Graham-Newman for two years?

**human_answer：** $175,000 

**群組 0**
- `berkshire_hathaway_part_i`：… They end up winding down the firm. Warren, Susie and little Susie, their daughter moved back to Omaha in 1956, this time for good.  Here's the plan. Tell me how well you think this is going to work. **Warren's net worth is about $175,000 at this point after working at Graham-Newman for two years.** Ben: It's that a few million dollars by today's? David: Yeah. The average yearly salary for a worker in the United States at that point is $4800, and he has $175,000 saved up in the bank account, and…

**flags：** （無）

---

## q66（berkshire_hathaway_part_i）

**題目：** On which day of the week did Warren Buffet talked with Lorimer and for how long?

**human_answer：** On Saturday for 4 hours

**群組 0**
- `berkshire_hathaway_part_i`：…de beating this guy. He's a Graham disciple. He runs all the investments at GEICO. Warren just starts peppering him with questions. Lorimer is super impressed. He's like, who is this 19 year old kid? **They talked for four hours that Saturday morning.** Davey tells Warren all about how GEICO works, how the insurance industry works, tells him about this magical thing called float. Warren has seen the revelation of, God has handed down the 10 commandm…

**flags：** （無）

---

## q67（whatsapp）

**題目：** Which company, in addition to Facebook and Google, showed interest in WhatsApp?

**human_answer：** Tencent

**群組 0**
- `whatsapp`：…lion users. Now, we get to early 2014. They’ve done the second Sequoia deal and this is really interesting. There’s only been a very little reporting on this. We have only a few tidbits to go on, but **apparently Tencent, which had this [...] as we’ve chronicled had developed the WeChat—once WeChat and QQ before that, they’re the largest social and messaging app in China—was ready to do a deal to buy WhatsApp in the high single digit billions.** The deal was pretty far along and Pony Ma, the CEO, was scheduled to come over to California to finalize the deal with Jan and Brian and Jim, but he had to have back surgery and had to delay the trip…
- `whatsapp`：…Ben: Which is I think one of six or seven at the time. David: Nobody else. The only Facebook employee board members are Mark and Sheryl, and everyone else is outside board member. This is pretty big. **It’s unclear if Facebook knew about Tencent, but they knew about Google and they really did not want Google to acquire WhatsApp.** Jan says, “Okay, interesting. Thank you very much.” The next day, he and Brian go down to Google. They meet with Larry Page, they talked for an hour, have a nice conversation.  Ben: Where is Google i…

**flags：** （無）

---

## q68（whatsapp）

**題目：** During high school year, which online security community Jan Koum was part of? 

**human_answer：** w00w00

**群組 0**
- `whatsapp`：…rough them, teaching himself, probably working on the school computers, learning how to program, and then returning them to the store, getting the money back after he's done. He ends up through this. **While he's still in highschool, he joins a hacker group online called w00w00.** Ben: That's leetspeak w00w00. David: Leetspeak w00w00. He ends up meeting after co-founder Shawn Fanning through that and he finds his community on the Internet. After highschool and through all of t…

**flags：** （無）

---

## q69（whatsapp）

**題目：** What business strategies did Jan used to increase the popularity of the WhatsApp product?

**human_answer：** Changing the app's name was a growth hack to attract new users on a weekly basis, thereby ensuring the app would display as a new app. 

**群組 0**
- `whatsapp`：…or not read. It was the cool network to be on. David: It was the blue bubble. So, Brian’s advising at this point and their friend Alex is helping them. They realized pretty quickly and remember also, **they had this user base because they kept doing these growth hacks of changing the name and getting new people coming in every week.** They had this user base and the users were like, “Guys, I really just want to message. These away messages are nice, but can you please implement messaging?” Ben: Yeah, and they found that people wer…

**flags：** answer_not_unique

**note：** 題目問「strategies」（複數、範圍廣），human_answer 只給改名這一招；答其他策略的答案可能被判錯。

---

## q70（disney_plus）

**題目：** What company did Disney invest in and eventually purchase for the technology to enable their streaming services platform?

**human_answer：** BAMTech

**群組 0**
- `disney_plus`：…witter and all that. I'm sure that was part of it, but, honestly, the deal also just doesn’t make any sense. What they do instead, as we talked about in our BAMTech episode, makes so much more sense, **is they invested and then they acquire BAMTech, which is just a technology provider and the best in the business—other than Netflix—of delivering streaming content** both for live sports, for powering HBO Now, and entertainment content services like Netflix, Disney Plus, and all these into the company. Ben: Then Twitter is my biggest thing that I want to talk abo…

**flags：** （無）

---

## q71（disney_plus）

**題目：** What was the result of the shareholder no confidence bid against Bob Eisner after the failed Disney takeover bid by Comcast?

**human_answer：** 43% No Confidence

**群組 0**
- `disney_plus`：…e this bid impossible to go through. David: Yeah. I haven’t seen this in a while. It was history turning on at knife point. The bid collapses but the shareholder meeting still has to happen in March. **An astounding 43% of Disney shareholders vote no confidence at Eisner at the shareholder meeting.** That’s insane. That never, never happens. Ben: Yeah. Whenever I get those things in the mail. I’m always like, “Ha ha ha,” like I can have anything to deal with this decision. David: Yeah. In the imm…

**flags：** （無）

**note：** 題目把 Michael Eisner 寫成 Bob Eisner，但指的是誰很清楚。

---

## q72（disney_plus）

**題目：** What position did Bob Eisner have and in what company when Disney acquired it?

**human_answer：** COO at Capital Cities

**群組 0**
- `disney_plus`：…nvestor mindset and really excellent business management into the creative industry that is in both sports and entertainment within ABC. Tom was a CEO of Capital Cities, Dan was COO; they were a duo. **When Dan retired, Tom asked Bob to become his COO and replace Dan.** That’s how much he’s, like we say, cut from the cloth of this Tom Murphy, Dan Burke, Warren Buffett style of management. Bob keeps rising. First, he gets promoted to run ABC Entertainment, where he f…

**flags：** ambiguous_wording

**note：** 題目寫「Bob Eisner」，實際是 Bob Iger（Capital Cities 的 COO）；Michael Eisner 是 Disney CEO，題目指涉不清。

---

## q73（enron）

**題目：** What did Jeffrey Skilling say to the dean of Harvard Business School during his entrance interview?

**human_answer：** "I'm fucking smart."

**群組 0**
- `enron`：…appy to broadcast the story—he got in because the dean of Harvard Business School interviewed him on a trip to Houston. I think Skilling was working in Houston at the time. He had graduated from SMU. **The dean interviewed him and asked him if he was smart. Skilling replied to the dean, I'm effing smart.** He didn't say it in exactly those words. Ben: This is a family-friendly podcast. We're not Jeff Skilling. David: Although, we will actually say the words of some profanity that Skilling utters later,…

**flags：** （無）

---

## q74（enron）

**題目：** What was the singular condition that Jeffrey Skilling requested before joining Enron?

**human_answer：** Market-to-market accounting

**群組 0**
- `enron`：…e, starts this new division. Ben: It is worth pointing out that the thing that he made a necessary condition in order for him to join and do this. Do you know what that thing is? David: I don't. Ben: **It was that Jeff Skilling insisted that in order to join Enron and start this new division, Ken Lay and the board had to agree to use mark-to-market accounting.** David: I did not realize that Skilling was looking that far ahead and made it a condition of his joining. Ben: This shows how unbelievably savvy he is. He realized he couldn't build a business. David…

**flags：** （無）

---

## q75（enron）

**題目：** What historic event took investigative pressure off of Enron before its stock collapsed?

**human_answer：** September 11th

**群組 0**
- `enron`：…thing. Ben: No need for confrontation, I don't think we should do anything about this. David: No need for action. This is August 2001. Think about that. We are now mere days away from September 11th. **September 11th happens. Terrible, obviously awful. But in a crazy way, this was a reprieve for Enron. It took everybody's eye off the ball of the investor community and the press of how bad things were getting at Enron.** Ben: It also gave them cover to say, geez, every stock's down right now. David: They needed this, because partially, due to the events of September 11th, but a ticking time bomb was going to happen a…

**flags：** （無）

---

## q76（enron）

**題目：** How did Enron remove investments from its accounting books?

**human_answer：** Special purpose entities

**群組 0**
- `enron`：… kickstart the market, bootstrap supply for this derivatives market. They're doing all this financing for drillers out there for oil producers. They don't really want those assets on the Enron books. **They devise this scheme that they become acquainted with through Arthur Andersen, through the accountants and auditors, of using special-purpose entities to package up these investments that they're making in producers, and get them off of the Enron books.** It turns out, they learn through doing this, that at the time, if you set up a separate legal entity from the company, a special-purpose entity—this is different than a special-purpose vehicle that p…

**flags：** （無）

---

## q77（enron）

**題目：** The fall of Enron is similar to what other bankruptcy from 2022?

**human_answer：** FTX

**群組 0**
- `enron`：…avid: Including in 2001, the year it went bankrupt. Ben: Unbelievable. Less than a year after its stock hit an all time high, Enron filed for the largest bankruptcy in American history to that point. **This story is every bit as crazy as the FTX story that we are all watching play out in real time.** The parallels are totally uncanny. A financial trading company that got over leveraged, thought they could do no wrong and got tangled up in a web of self-dealing to try and paper over their problems…

**flags：** （無）

---

## q78（ftx_with_sam_bankmanfried_mario_gabriele）

**題目：** What metrics did FTX judge itself by?

**human_answer：** Become the biggest crypto exchange, did we succeed in getting retail users, did we expand beyond crypto.

**群組 0**
- `ftx_with_sam_bankmanfried_mario_gabriele`：…nt me the other side where you're like, that was a failing grade based on what we had, or potentially more interesting, what's like the C? Sam: What are the metrics we're going to judge ourselves by? **One of them is, did we become the biggest crypto exchange?** That's clearly going to be one of the core metrics here. I think thinking about did we ever succeed at getting retail users at penetrating that market is going to be one of the things that I think we…

**群組 1**
- `ftx_with_sam_bankmanfried_mario_gabriele`：…ng, what's like the C? Sam: What are the metrics we're going to judge ourselves by? One of them is, did we become the biggest crypto exchange? That's clearly going to be one of the core metrics here. **I think thinking about did we ever succeed at getting retail users at penetrating that market is going to be one of the things that I think we're going to grade ourselves on**, which I think I'm cautiously optimistic about, but we haven't proven that. We've never really gone big in that segment before. So I think that that's going to be one of the big things here. Then I t…

**群組 2**
- `ftx_with_sam_bankmanfried_mario_gabriele`：…elves on, which I think I'm cautiously optimistic about, but we haven't proven that. We've never really gone big in that segment before. So I think that that's going to be one of the big things here. **Then I think, did we manage to expand beyond crypto is going to be one of the big metrics.** Ben: In other jurisdictions, you can trade equities at 9:00 PM on a Saturday, or at least, assets that look like equities on your exchange. I can go buy Tesla stock-ish. Sam: That's right. I think th…

**flags：** （無）

---

## q79（the_electronic_arts_ipo_with_trip_hawkins）

**題目：** When was Trip Hawkins exposed to Computers?

**human_answer：** Sophomore year of high school

**群組 0**
- `the_electronic_arts_ipo_with_trip_hawkins`：…assionate about doing about it?" I had the good fortune to have those things happen. David: On the environment front, was it your senior year in high school you were first exposed to computers? Trip: **Actually, earlier in high school, I think I was maybe a sophomore, I was trying to get my friends to play these games.** A few of the nerdiest friends loved the games too. We all loved it, we all kind of saw what the value was, and a whole lot more friends, kids, they would drift back to watching televisions. It was to…

**flags：** （無）

---

## q80（the_electronic_arts_ipo_with_trip_hawkins）

**題目：** What was Trip Hawkins favtorite game growing up?

**human_answer：** Strat-O-Matic

**群組 0**
- `the_electronic_arts_ipo_with_trip_hawkins`：…You would put the thing on a spinner, and you'd hit the spinner with your finger. David: I remember this. I had one of these growing up in the ‘80s too. Trip: Yeah. A lot of people remember that one. **They don't remember my favorite one, which is called Strat-O-Matic.** Again, it was a game invented in the '60s. You roll dice, and there are all these player cards, and you would look up the result. Heck, I was about 10 when I basically, on my own, figured out Bayesia…

**flags：** （無）
