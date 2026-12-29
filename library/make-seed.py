import random, datetime, os
random.seed(20260927)
D="."

authors = [
 ("R K Narayan",1906,2001,"English"),("Khushwant Singh",1915,2014,"English"),
 ("Munshi Premchand",1880,1936,"Hindi"),("Rabindranath Tagore",1861,1941,"Bengali"),
 ("Mahasweta Devi",1926,2016,"Bengali"),("Amrita Pritam",1919,2005,"Punjabi"),
 ("Ismat Chughtai",1915,1991,"Urdu"),("Arundhati Roy",1961,None,"English"),
 ("Vikram Seth",1952,None,"English"),("Jhumpa Lahiri",1967,None,"English"),
 ("Ruskin Bond",1934,None,"English"),("Anita Desai",1937,None,"English"),
 ("Perumal Murugan",1966,None,"Tamil"),("Kiran Desai",1971,None,"English"),
 ("Shrilal Shukla",1925,2011,"Hindi"),("U R Ananthamurthy",1932,2014,"Kannada"),
 ("V S Khandekar",1898,1976,"Marathi"),("P L Deshpande",1919,2000,"Marathi"),
 ("Amitav Ghosh",1956,None,"English"),("Sudha Murty",1950,None,"English"),
]
books = [
 ("Malgudi Days",1,"1943-01-01",4,29500,"F-01"),("The Guide",1,"1958-01-01",3,32500,"F-01"),
 ("Swami and Friends",1,"1935-01-01",2,27500,"F-01"),
 ("Train to Pakistan",2,"1956-01-01",3,34900,"F-02"),("Delhi",2,"1990-01-01",1,39900,"F-02"),
 ("Godaan",3,"1936-01-01",3,24900,"H-01"),("Nirmala",3,"1927-01-01",2,19900,"H-01"),
 ("Gitanjali",4,"1910-01-01",2,21000,"B-01"),("The Home and the World",4,"1916-01-01",2,28000,"B-01"),
 ("Hajar Churashir Maa",5,"1974-01-01",1,26500,"B-02"),("Breast Stories",5,"1997-01-01",1,31000,"B-02"),
 ("Pinjar",6,"1950-01-01",2,22500,"P-01"),
 ("Lihaaf",7,"1942-01-01",1,18900,"U-01"),
 ("The God of Small Things",8,"1997-01-01",5,45000,"F-03"),
 ("The Ministry of Utmost Happiness",8,"2017-01-01",2,52500,"F-03"),
 ("A Suitable Boy",9,"1993-01-01",3,69900,"F-04"),("An Equal Music",9,"1999-01-01",1,41000,"F-04"),
 ("Interpreter of Maladies",10,"1999-01-01",3,37500,"F-05"),
 ("The Namesake",10,"2003-01-01",4,39900,"F-05"),("Unaccustomed Earth",10,"2008-01-01",2,42500,"F-05"),
 ("The Room on the Roof",11,"1956-01-01",4,19900,"C-01"),
 ("Rusty Runs Away",11,"2002-01-01",3,17500,"C-01"),
 ("A Flight of Pigeons",11,"1978-01-01",2,20500,"C-01"),
 ("Clear Light of Day",12,"1980-01-01",2,33500,"F-06"),
 ("In Custody",12,"1984-01-01",1,31500,"F-06"),
 ("One Part Woman",13,"2010-01-01",2,29900,"T-01"),("Poonachi",13,"2016-01-01",1,32000,"T-01"),
 ("The Inheritance of Loss",14,"2006-01-01",2,44000,"F-07"),
 ("Raag Darbari",15,"1968-01-01",2,27900,"H-02"),
 ("Samskara",16,"1965-01-01",1,25500,"K-01"),
 ("Yayati",17,"1959-01-01",2,30500,"M-01"),("Kraunch Vadh",17,"1942-01-01",1,23500,"M-01"),
 ("Batatyachi Chal",18,"1958-01-01",3,22000,"M-02"),
 ("Vyakti Ani Valli",18,"1966-01-01",2,24500,"M-02"),
 ("The Shadow Lines",19,"1988-01-01",2,35500,"F-08"),
 ("Sea of Poppies",19,"2008-01-01",3,48500,"F-08"),
 ("The Hungry Tide",19,"2004-01-01",1,40500,"F-08"),
 ("Wise and Otherwise",20,"2002-01-01",5,23500,"N-01"),
 ("How I Taught My Grandmother to Read",20,"2004-01-01",6,17500,"C-02"),
 ("Three Thousand Stitches",20,"2017-01-01",3,25000,"N-01"),
]
first=["Asha","Ravi","Priya","Aditya","Sneha","Rohan","Meera","Nikhil","Kavita","Arjun",
"Deepa","Sandeep","Anjali","Vikas","Pooja","Amit","Shruti","Manish","Neha","Gaurav",
"Swati","Rahul","Ishita","Pranav","Trupti","Yash","Madhuri","Kunal"]
last=["Kulkarni","Shinde","Deshpande","Joshi","Patil","Jadhav","Gokhale","Bhosale","Kale",
"Naik","Pawar","Sathe","Ranade","Phadke","Gadgil","Lele","Kelkar","Apte","Bapat","Chitale"]
cats=["Fiction","Short Stories","Poetry","Classics","Translation","Children","Non-fiction",
      "Historical","Contemporary","Memoir"]

TODAY = datetime.date(2026,9,27)
lines=[]
lines.append("-- Seed data for the Kothrud Community Library.")
lines.append("-- Generated; regenerate with make-seed.py. 'Today' is 2026-09-27.\n")
lines.append("INSERT INTO authors (name, born, died, language) VALUES")
lines.append(",\n".join(
  "  (%s, %s, %s, %s)" % ("'"+a[0].replace("'","''")+"'", a[1] or "NULL", a[2] or "NULL", "'"+a[3]+"'")
  for a in authors)+";\n")

lines.append("INSERT INTO categories (name) VALUES")
lines.append(",\n".join("  ('%s')"%c for c in cats)+";\n")

lines.append("INSERT INTO books (title, author_id, published, isbn, copies, price_paise, shelf) VALUES")
brows=[]
for i,(t,aid,pub,cop,price,shelf) in enumerate(books, start=1):
    isbn = "978-81-%04d-%03d-%d" % (1000+i*7 % 9000, 100+i*3, i%10)
    brows.append("  ('%s', %d, DATE '%s', '%s', %d, %d, '%s')" %
                 (t.replace("'","''"), aid, pub, isbn, cop, price, shelf))
lines.append(",\n".join(brows)+";\n")

# members
mrows=[]
used=set()
for i in range(1,29):
    nm = "%s %s" % (first[i-1], last[(i*7)%len(last)])
    em = (first[i-1]+"."+last[(i*7)%len(last)]).lower()+"@example.com"
    while em in used: em = em.replace("@","%d@"%i)
    used.add(em)
    joined = TODAY - datetime.timedelta(days=random.randint(20, 2100))
    mem = random.choices(["standard","student","senior"], weights=[6,3,2])[0]
    dob_year = random.randint(1948, 2010)
    phone = "9%09d" % random.randint(100000000, 999999999)
    pincode = random.choice(["411038","411004","411029","411052","411021"])
    # a few deliberate NULLs, so the NULL lesson has real data to work with
    email_sql = "NULL" if i in (7, 19) else "'%s'"%em
    phone_sql = "NULL" if i in (4, 22) else "'%s'"%phone
    dob_sql = "NULL" if i in (11, 25, 26) else "DATE '%d-%02d-%02d'"%(dob_year, random.randint(1,12), random.randint(1,28))
    mrows.append("  ('%s', %s, %s, '%s', DATE '%s', '%s', %s)" %
                 (nm, email_sql, phone_sql, pincode, joined, mem, dob_sql))
lines.append("INSERT INTO members (name, email, phone, pincode, joined, membership, date_of_birth) VALUES")
lines.append(",\n".join(mrows)+";\n")

# book_categories
bc=[]
for bid in range(1, len(books)+1):
    picks = random.sample(range(1,len(cats)+1), random.randint(1,3))
    for c in picks: bc.append("  (%d, %d)"%(bid,c))
lines.append("INSERT INTO book_categories (book_id, category_id) VALUES")
lines.append(",\n".join(bc)+";\n")

# loans
lrows=[]
for _ in range(180):
    bid = random.randint(1,len(books)); mid = random.randint(1,28)
    borrowed = TODAY - datetime.timedelta(days=random.randint(1, 900))
    due = borrowed + datetime.timedelta(days=21)
    r = random.random()
    if r < 0.72:
        returned = borrowed + datetime.timedelta(days=random.randint(2, 40))
        if returned > TODAY: returned = None
    else:
        returned = None
    if returned is not None and returned > due:
        late = (returned - due).days
        fine = min(late*500, 20000)
        fine_sql = str(fine)
    elif returned is not None:
        fine_sql = "0"
    else:
        fine_sql = "NULL"
    ret_sql = "NULL" if returned is None else "DATE '%s'"%returned
    lrows.append("  (%d, %d, DATE '%s', DATE '%s', %s, %s)"%(bid,mid,borrowed,due,ret_sql,fine_sql))
lines.append("INSERT INTO loans (book_id, member_id, borrowed_on, due_on, returned_on, fine_paise) VALUES")
lines.append(",\n".join(lrows)+";\n")

open(D+"/seed.sql","w").write("\n".join(lines)+"\n")
print("seed.sql written:", os.path.getsize(D+"/seed.sql"), "bytes")
print("authors",len(authors),"books",len(books),"members",28,"categories",len(cats),"loans",180)
